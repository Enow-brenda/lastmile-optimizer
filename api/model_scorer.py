from __future__ import annotations
import math
import numpy as np
import pandas as pd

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

def _predict_tree(node,x):
    if node is None: return 0.0
    while not node.get("leaf", True):
        v=x[node["feature"]]
        left=node.get("left") or {"leaf":True,"value":0.0}
        right=node.get("right") or {"leaf":True,"value":0.0}
        if node.get("threshold") is None:
            cats=set(node.get("leftCategories") or [])
            node = left if float(v) in cats else right
        else:
            if np.isnan(v): node=left
            elif v <= node["threshold"]: node=left
            else: node=right
        if node is None: return 0.0
    return float(node.get("value",0.0))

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
