#!/usr/bin/env python
"""Train Spark MLlib GBT failure-risk model and export lightweight scorer artifact (no Spark needed at API serve time)."""
from __future__ import annotations
import argparse, json, math, os, re, sys
from pathlib import Path
import joblib, numpy as np, pandas as pd, yaml
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix, precision_recall_fscore_support, roc_auc_score

RANDOM_STATE = 42
DROP_COLS = {"attempt_id","order_id","attempt_ts","attempt_date","route_id","route_start_ts","failed"}
CAT_COLS = ["city","area","weather","traffic","primary_vehicle","category","delivery_area","address_type","access_constraint","landmark_clarity","address_difficulty"]
TE_COLS = ["agent_id","address_id"]

def load_cost_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f: cfg = yaml.safe_load(f)
    cost_fail = float(cfg["cost_fail"]); cost_prevent = float(cfg["cost_prevent"])
    return {"cost_fail": cost_fail, "cost_prevent": cost_prevent, "tau": float(cfg.get("tau", cost_prevent / cost_fail))}

def time_split_3(df: pd.DataFrame, ts_col: str = "attempt_ts", train_frac=0.7, val_frac=0.15):
    df = df.sort_values(ts_col).reset_index(drop=True); n=len(df)
    i_train=int(n*train_frac); i_val=int(n*(train_frac+val_frac))
    cut_train=df.loc[i_train,ts_col]; cut_val=df.loc[i_val,ts_col]
    train=df[df[ts_col]<cut_train].copy(); val=df[(df[ts_col]>=cut_train)&(df[ts_col]<cut_val)].copy(); test=df[df[ts_col]>=cut_val].copy()
    if min(len(train),len(val),len(test))==0:
        train=df.iloc[:i_train].copy(); val=df.iloc[i_train:i_val].copy(); test=df.iloc[i_val:].copy()
        cut_train=df.loc[i_train,ts_col]; cut_val=df.loc[min(i_val,n-1),ts_col]
    return train,val,test,cut_train,cut_val

def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    out=df.copy()
    if "attempt_number" in out.columns: out["is_reattempt"]=(pd.to_numeric(out["attempt_number"],errors="coerce").fillna(1)>1).astype(int)
    if {"delivery_distance_km","n_stops"}.issubset(out.columns):
        denom=pd.to_numeric(out["n_stops"],errors="coerce").replace(0,np.nan); dist=pd.to_numeric(out["delivery_distance_km"],errors="coerce")
        out["distance_per_stop"]=(dist/denom).fillna(dist); out["stops_per_km"]=(pd.to_numeric(out["n_stops"],errors="coerce")/dist.replace(0,np.nan)).fillna(0.0)
    if "address_difficulty" in out.columns: out["high_difficulty"]=(out["address_difficulty"].astype(str).str.lower()=="high").astype(int)
    if {"mins_since_route_start","n_stops"}.issubset(out.columns):
        denom=pd.to_numeric(out["n_stops"],errors="coerce").replace(0,np.nan)
        out["late_in_route"]=(pd.to_numeric(out["mins_since_route_start"],errors="coerce").fillna(0)/denom).fillna(0.0)
    if {"agent_prior_fail_rate","address_prior_fail_rate"}.issubset(out.columns):
        apr=pd.to_numeric(out["agent_prior_fail_rate"],errors="coerce").fillna(0); dpr=pd.to_numeric(out["address_prior_fail_rate"],errors="coerce").fillna(0)
        out["combined_prior_risk"]=apr+dpr; out["max_prior_risk"]=np.maximum(apr,dpr)
        if "is_reattempt" in out.columns: out["reattempt_addr_risk"]=out["is_reattempt"]*dpr
    if {"attempt_hour","traffic"}.issubset(out.columns):
        hour=pd.to_numeric(out["attempt_hour"],errors="coerce").fillna(12); traf=out["traffic"].astype(str).str.lower()
        out["rush_hour"]=hour.isin([8,9,10,17,18,19,20]).astype(int); out["high_traffic_flag"]=traf.isin(["high","very high","jam","heavy"]).astype(int)
        out["rush_x_traffic"]=out["rush_hour"]*out["high_traffic_flag"]; out["night_hour"]=((hour>=20)|(hour<=6)).astype(int)
    if "agent_rating_mean" in out.columns: out["low_agent_rating"]=(pd.to_numeric(out["agent_rating_mean"],errors="coerce").fillna(5)<4.0).astype(int)
    if {"weather","high_difficulty"}.issubset(out.columns):
        bad=out["weather"].astype(str).str.lower().isin(["stormy","rainy","fog","sandstorms"]).astype(int); out["bad_weather_hard_addr"]=(bad*out["high_difficulty"]).astype(int)
    return out

def smoothed_target_encode(train,val,test,col,target,m=30.0):
    global_mean=float(train[target].mean()); stats=train.groupby(col)[target].agg(["mean","count"])
    smooth=(stats["count"]*stats["mean"]+m*global_mean)/(stats["count"]+m); out_name=f"{col}_te"
    for frame in (train,val,test): frame[out_name]=frame[col].map(smooth).fillna(global_mean).astype(float)
    return out_name, global_mean

def fit_calibrator(p_raw,y_true):
    p_raw=np.asarray(p_raw,dtype=float); y_true=np.asarray(y_true,dtype=int)
    if len(np.unique(p_raw))<5 or len(np.unique(y_true))<2: return None
    iso=IsotonicRegression(out_of_bounds="clip",y_min=0.0,y_max=1.0); iso.fit(p_raw,y_true); return iso
def apply_calibrator(calibrator,p_raw):
    p_raw=np.asarray(p_raw,dtype=float)
    return np.clip(calibrator.predict(p_raw),0.0,1.0) if calibrator is not None else np.clip(p_raw,0.0,1.0)

def eval_block(y_true,p_fail,tau,cost_fail,cost_prevent):
    y_true=np.asarray(y_true,dtype=int); p_fail=np.asarray(p_fail,dtype=float); y_pred=(p_fail>=tau).astype(int)
    precision,recall,f1,_=precision_recall_fscore_support(y_true,y_pred,average="binary",zero_division=0)
    tn,fp,fn,tp=confusion_matrix(y_true,y_pred,labels=[0,1]).ravel()
    total_cost=(tp+fp)*cost_prevent+fn*cost_fail; baseline_cost=int((y_true==1).sum())*cost_fail
    return {"n":int(len(y_true)),"base_rate":float(np.mean(y_true)),
            "roc_auc":float(roc_auc_score(y_true,p_fail)) if len(np.unique(y_true))>1 else None,
            "pr_auc":float(average_precision_score(y_true,p_fail)) if len(np.unique(y_true))>1 else None,
            "brier":float(brier_score_loss(y_true,p_fail)),"tau":float(tau),
            "precision":float(precision),"recall":float(recall),"f1":float(f1),
            "tp":int(tp),"fp":int(fp),"tn":int(tn),"fn":int(fn),
            "policy_total_cost":float(total_cost),"baseline_do_nothing_cost":float(baseline_cost),
            "cost_savings_vs_do_nothing":float(baseline_cost-total_cost)}

def topk_report(y_true,p_fail,ks=(0.05,0.1,0.2)):
    y_true=np.asarray(y_true,dtype=int); p_fail=np.asarray(p_fail,dtype=float); n=len(y_true); order=np.argsort(-p_fail); base=float(y_true.mean()) if n else 0.0; out={}
    for k in ks:
        m=max(1,int(round(n*k))); idx=order[:m]; prec=float(y_true[idx].mean()); rec=float(y_true[idx].sum()/y_true.sum()) if y_true.sum()>0 else 0.0
        out[f"top_{int(k*100)}pct"]={"k_pct":k,"n_flagged":m,"precision":prec,"recall":rec,"lift":float(prec/base) if base>0 else None}
    return out

def calibration_bins(y_true,p_fail,n_bins=10):
    y_true=np.asarray(y_true,dtype=float); p_fail=np.asarray(p_fail,dtype=float); bins=np.linspace(0.0,1.0,n_bins+1); out=[]
    for i in range(n_bins):
        lo,hi=bins[i],bins[i+1]; mask=(p_fail>=lo)&(p_fail<hi if i<n_bins-1 else p_fail<=hi)
        if mask.sum()==0: continue
        out.append({"bin_lo":float(lo),"bin_hi":float(hi),"count":int(mask.sum()),"mean_pred":float(p_fail[mask].mean()),"frac_pos":float(y_true[mask].mean())})
    return out

def _encode_frame(df, cat_cols, num_cols, cat_maps, num_medians, feature_names):
    n=len(df); cols={}
    for c in num_cols:
        v=pd.to_numeric(df[c],errors="coerce") if c in df.columns else pd.Series([np.nan]*n,index=df.index)
        cols[c]=v.fillna(num_medians.get(c,0.0)).astype(float).to_numpy()
    for c in cat_cols:
        mapping=cat_maps.get(c,{})
        s=df[c].astype(str).fillna("__MISSING__") if c in df.columns else pd.Series(["__MISSING__"]*n,index=df.index)
        cols[c]=s.map(mapping).fillna(-1.0).astype(float).to_numpy()
    return np.column_stack([cols[name] for name in feature_names]).astype(np.float64)

def _node_to_dict(node):
    # node is pyspark.ml.classification.DecisionTreeClassificationModel internal java node accessed via _java_obj
    # but easier: use the python wrapper's debug string? No - unreliable. Use java reflection.
    try:
        # LeafNode has no leftChild; InternalNode does
        left = node.leftChild()
        right = node.rightChild()
        split = node.split()
        feat = int(split.featureIndex())
        # ContinuousSplit has threshold(); CategoricalSplit has leftCategories()
        try:
            thresh = float(split.threshold())
            return {'leaf':False,'feature':feat,'threshold':thresh,'left':_node_to_dict(left),'right':_node_to_dict(right)}
        except Exception:
            # categorical split: leftCategories are the categories going left
            cats = [float(x) for x in list(split.leftCategories())]
            return {'leaf':False,'feature':feat,'threshold':None,'leftCategories':cats,'left':_node_to_dict(left),'right':_node_to_dict(right)}
    except Exception:
        # leaf
        try:
            pred = float(node.prediction())
        except Exception:
            pred = 0.0
        return {'leaf':True,'value':pred}

def _export_tree(tree_model):
    root = tree_model._java_obj.rootNode()
    return _node_to_dict(root)

def _predict_tree(node,x):
    if node is None: return 0.0
    while not node.get('leaf', True):
        v=x[node['feature']]
        left=node.get('left') or {'leaf':True,'value':0.0}
        right=node.get('right') or {'leaf':True,'value':0.0}
        if node.get('threshold') is None:
            cats=set(node.get('leftCategories') or [])
            node = left if float(v) in cats else right
        else:
            if np.isnan(v): node=left
            elif v <= node['threshold']: node=left
            else: node=right
        if node is None: return 0.0
    return float(node.get('value',0.0))

def _predict_gbt(trees, tree_weights, x):
    margin = sum(float(w)*_predict_tree(t,x) for t,w in zip(trees,tree_weights))
    p1 = 1.0/(1.0+math.exp(-2.0*margin))
    return float(np.clip(p1,0.0,1.0)), float(margin)

class SparkGBTNativeModel:
    # Lightweight scorer for exported Spark GBT trees (no Spark dependency).
    def __init__(self, feature_names, cat_cols, num_cols, cat_maps, num_medians, trees, tree_weights):
        self.feature_names=list(feature_names); self.cat_cols=list(cat_cols); self.num_cols=list(num_cols)
        self.cat_maps=cat_maps; self.num_medians=num_medians; self.trees=trees; self.tree_weights=[float(w) for w in tree_weights]
    def predict_proba(self, X):
        mat = _encode_frame(X,self.cat_cols,self.num_cols,self.cat_maps,self.num_medians,self.feature_names) if isinstance(X,pd.DataFrame) else np.asarray(X,dtype=np.float64)
        probs=np.zeros((mat.shape[0],2),dtype=np.float64)
        for i in range(mat.shape[0]):
            p1,_=_predict_gbt(self.trees,self.tree_weights,mat[i]); probs[i,1]=p1; probs[i,0]=1.0-p1
        return probs

def build_spark_session(master="local[2]"):
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)
    from pyspark.sql import SparkSession
    spark=(SparkSession.builder.appName("LastMile-Train-GBT").master(master)
           .config("spark.driver.memory","2g").config("spark.sql.shuffle.partitions","4")
           .config("spark.ui.showConsoleProgress","false").config("spark.ui.enabled","false")
           .config("spark.driver.host","127.0.0.1").getOrCreate())
    spark.sparkContext.setLogLevel("WARN"); return spark

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--features",default="data/artifacts/curated/features.parquet")
    ap.add_argument("--out",default="data/artifacts/model")
    ap.add_argument("--cost-config",default="config/cost_config.yaml")
    ap.add_argument("--train-frac",type=float,default=0.70)
    ap.add_argument("--val-frac",type=float,default=0.15)
    ap.add_argument("--max-depth",type=int,default=4)
    ap.add_argument("--max-iter",type=int,default=120)
    ap.add_argument("--step-size",type=float,default=0.03)
    ap.add_argument("--min-instances-per-node",type=int,default=25)
    ap.add_argument("--master",default="local[2]")
    args=ap.parse_args()
    features_path=Path(args.features); out_dir=Path(args.out); out_dir.mkdir(parents=True,exist_ok=True)
    cost=load_cost_config(Path(args.cost_config))
    df=pd.read_parquet(features_path)
    if "failed" not in df.columns or "attempt_ts" not in df.columns: raise ValueError("features.parquet must contain 'failed' and 'attempt_ts'")
    df["attempt_ts"]=pd.to_datetime(df["attempt_ts"],utc=False); df=df.sort_values("attempt_ts").reset_index(drop=True); df=add_derived_features(df)
    train_df,val_df,test_df,cut_train,cut_val=time_split_3(df,"attempt_ts",train_frac=args.train_frac,val_frac=args.val_frac)
    te_cols_out=[]; te_maps={}
    for col in TE_COLS:
        if col in df.columns:
            out_name,gmean=smoothed_target_encode(train_df,val_df,test_df,col,"failed",m=30.0); te_cols_out.append(out_name); te_maps[col]={"global_mean":gmean}
    feature_cols=[c for c in df.columns if c not in DROP_COLS and c not in TE_COLS]
    for c in te_cols_out:
        if c not in feature_cols: feature_cols.append(c)
    cat_cols=[c for c in CAT_COLS if c in feature_cols]; num_cols=[c for c in feature_cols if c not in cat_cols]
    cat_maps={c:{v:float(i) for i,v in enumerate(sorted(pd.Series(train_df[c].astype(str).fillna("__MISSING__").unique()).tolist()))} for c in cat_cols}
    num_medians={}
    for c in num_cols:
        med=pd.to_numeric(train_df[c],errors="coerce").median(); num_medians[c]=float(med) if pd.notna(med) else 0.0
    X_train=_encode_frame(train_df,cat_cols,num_cols,cat_maps,num_medians,feature_cols)
    X_val=_encode_frame(val_df,cat_cols,num_cols,cat_maps,num_medians,feature_cols)
    X_test=_encode_frame(test_df,cat_cols,num_cols,cat_maps,num_medians,feature_cols)
    y_train=train_df["failed"].astype(int).to_numpy(); y_val=val_df["failed"].astype(int).to_numpy(); y_test=test_df["failed"].astype(int).to_numpy()

    spark=build_spark_session(args.master)
    try:
        from pyspark.ml.linalg import Vectors
        from pyspark.ml.classification import GBTClassifier
        def to_spark(X,y):
            return spark.createDataFrame([(float(y[i]), Vectors.dense(X[i].tolist())) for i in range(len(y))], ["label","features"])
        train_sdf=to_spark(X_train,y_train).cache(); val_sdf=to_spark(X_val,y_val).cache(); test_sdf=to_spark(X_test,y_test).cache()
        train_sdf.count(); val_sdf.count(); test_sdf.count()
        max_bins=max(32, max((len(m) for m in cat_maps.values()), default=0) + 4)
        gbt=GBTClassifier(featuresCol="features",labelCol="label",maxDepth=args.max_depth,maxIter=args.max_iter,stepSize=args.step_size,subsamplingRate=0.8,featureSubsetStrategy="sqrt",seed=RANDOM_STATE,maxBins=max_bins,minInstancesPerNode=args.min_instances_per_node)
        model=gbt.fit(train_sdf)
        def spark_pred(sdf):
            rows=model.transform(sdf).select("label","probability","rawPrediction").collect()
            y=np.array([float(r["label"]) for r in rows],dtype=int); p=np.array([float(r["probability"][1]) for r in rows],dtype=float)
            return y,p
        _,p_val_raw=spark_pred(val_sdf); _,p_test_raw=spark_pred(test_sdf); _,p_train_raw=spark_pred(train_sdf)
        trees=[_export_tree(t) for t in model.trees]; tree_weights=[float(w) for w in model.treeWeights]
        SparkGBTNativeModel.__module__ = "api.model_scorer"
    exported=SparkGBTNativeModel(feature_cols,cat_cols,num_cols,cat_maps,num_medians,trees,tree_weights)
        p_test_export=exported.predict_proba(pd.DataFrame(X_test,columns=feature_cols))[:,1]
    finally:
        spark.stop()

    # calibrate on exported scorer probabilities (matches serving) for alignment
    p_val_export=exported.predict_proba(pd.DataFrame(X_val,columns=feature_cols))[:,1]
    p_train_export=exported.predict_proba(pd.DataFrame(X_train,columns=feature_cols))[:,1]
    calibrator=fit_calibrator(p_val_export,y_val)
    p_train=apply_calibrator(calibrator,p_train_export); p_val=apply_calibrator(calibrator,p_val_export); p_test=apply_calibrator(calibrator,p_test_export)
    tau=float(cost["tau"])
    # val-cost selected tau for reporting
    grid=np.linspace(0.01,0.99,99); baseline=float((y_val==1).sum())*cost["cost_fail"]; best_tau,best_cost=tau,baseline
    for t in grid:
        yhat=(p_val>=t).astype(int); tn,fp,fn,tp=confusion_matrix(y_val,yhat,labels=[0,1]).ravel(); c=float((tp+fp)*cost["cost_prevent"]+fn*cost["cost_fail"])
        if c<best_cost: best_cost,best_tau=c,float(t)
    metrics={"model":"spark_gbt_native","trainer":"pyspark.ml.classification.GBTClassifier","random_state":RANDOM_STATE,
             "n_total":int(len(df)),"n_train":int(len(train_df)),"n_val":int(len(val_df)),"n_test":int(len(test_df)),
             "split":{"train_frac":args.train_frac,"val_frac":args.val_frac,"test_frac":round(1-args.train_frac-args.val_frac,4)},
             "cutoff_train_end":str(cut_train),"cutoff_val_end":str(cut_val),
             "n_features_input":len(feature_cols),"cat_features":cat_cols,"num_features":num_cols,"target_encoded":te_cols_out,
             "calibration":{"method":"isotonic" if calibrator is not None else "none"},
             "threshold":{"tau_theory":tau,"tau_selected_val_cost":best_tau,"tau_best_cost":best_cost,"baseline_cost":baseline},
             "chosen_policy":{"tau":tau,"rationale":"calibrated probabilities; theoretical cost-optimal tau=cost_prevent/cost_fail"},
             "train":eval_block(y_train,p_train,tau=tau,cost_fail=cost["cost_fail"],cost_prevent=cost["cost_prevent"]),
             "val":eval_block(y_val,p_val,tau=tau,cost_fail=cost["cost_fail"],cost_prevent=cost["cost_prevent"]),
             "test":eval_block(y_test,p_test,tau=tau,cost_fail=cost["cost_fail"],cost_prevent=cost["cost_prevent"]),
             "test_raw_uncalibrated":eval_block(y_test,p_test_raw,tau=tau,cost_fail=cost["cost_fail"],cost_prevent=cost["cost_prevent"]),
             "topk_test":topk_report(y_test,p_test),"calibration_bins_test":calibration_bins(y_test,p_test),
             "cost_config":cost,"data_source":str(features_path).replace("\\","/"),
              "spark_params":{"maxDepth":args.max_depth,"maxIter":args.max_iter,"stepSize":args.step_size,"subsamplingRate":0.8,"featureSubsetStrategy":"sqrt","minInstancesPerNode":args.min_instances_per_node,"maxBins":max_bins}}
    schema={"label":"failed","feature_columns":feature_cols,"cat_features":cat_cols,"num_features":num_cols,
            "dtypes":{c:str(train_df[c].dtype) for c in feature_cols},"tau":tau,"tau_theory":tau,"tau_selected_val_cost":best_tau,
            "cost_fail":cost["cost_fail"],"cost_prevent":cost["cost_prevent"],"target_encoded":te_cols_out,
            "te_global_means":{k:v["global_mean"] for k,v in te_maps.items()},"calibration":"isotonic" if calibrator is not None else "none","model":"spark_gbt_native"}
    artifact={"format":"spark_gbt_native_v1","pipeline":exported,"calibrator":calibrator,"schema":schema,"te_cols":TE_COLS,"te_global_means":{k:v["global_mean"] for k,v in te_maps.items()}}
    joblib.dump(artifact,out_dir/"model.joblib")
    (out_dir/"metrics.json").write_text(json.dumps(metrics,indent=2),encoding="utf-8")
    (out_dir/"feature_schema.json").write_text(json.dumps(schema,indent=2),encoding="utf-8")
    t=metrics["test"]; tr=metrics["test_raw_uncalibrated"]
    print(f"[train-spark-gbt] rows total={metrics['n_total']} train={metrics['n_train']} val={metrics['n_val']} test={metrics['n_test']}")
    print(f"[test-cal]  AUC={t['roc_auc']:.4f} PR-AUC={t['pr_auc']:.4f} Brier={t['brier']:.4f} base={t['base_rate']:.4f}")
    print(f"[test-raw]  AUC={tr['roc_auc']:.4f} PR-AUC={tr['pr_auc']:.4f} Brier={tr['brier']:.4f}")
    print(f"[test-cal]  tau={t['tau']:.2f} P={t['precision']:.3f} R={t['recall']:.3f} F1={t['f1']:.3f} tp={t['tp']} fp={t['fp']} fn={t['fn']} tn={t['tn']}")
    print(f"[topk-test] {json.dumps(metrics['topk_test'])}")
    mae=float(np.mean(np.abs(p_test_export - p_test_raw))) if len(p_test_raw)==len(p_test_export) else -1.0
    print(f"[export-sanity] mae_spark_vs_exported_raw_prob={mae:.6f}")
    print(f"[write] {out_dir/'model.joblib'}")
    print(f"[write] {out_dir/'metrics.json'}")
    print(f"[write] {out_dir/'feature_schema.json'}")

if __name__ == "__main__":
    main()
