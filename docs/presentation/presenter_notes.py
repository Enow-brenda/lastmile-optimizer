"""Presenter notes, kept separate so the deck builder stays readable."""

NOTES = {
    1: """TIMING: 0:35.

SAY: Good morning. We are Ivana and Eweh, and our project is LastMile Optimizer. The question is simple: can we predict which last-mile delivery attempts are likely to fail before the driver leaves? The answer is a complete, reproducible cloud-native system: Docker, MinIO, Spark and Sedona, a Spark MLlib model, FastAPI, MongoDB and a React interface.

This is not a slide-only project. We will show the working system live at the end. The deck gives you the reasoning, the architecture and the honest results; the demo proves that the pieces actually run together.

ROADMAP: We will cover the problem, scope, methodology, architecture, data, geospatial work, the model, results, the live walkthrough, and the limitations. Keep the key message in mind: this is an end-to-end engineering project, not just a model notebook.""",
    2: """TIMING: 1:00.

SAY: Last-mile delivery is where the promise to the customer is most fragile. A failed attempt can mean the customer was not available, the address was hard to find, access was blocked, or the route plan was unrealistic. Every failed attempt creates cost and a worse customer experience.

Across the cleaned data, the primary failure rate is 17.77 percent. That is not a rare edge case. We also found 40 hotspot zones across 145 analysed zones: 18 Critical and 22 High. Those are the areas where failures concentrate.

The important framing is that we are not trying to predict traffic or solve every operational problem. We are trying to produce an early warning at the attempt level using only information available before departure. That keeps the model usable in practice and avoids leakage.

So the deck is really about one decision: where should operations pay attention before the driver leaves?""",
    3: """TIMING: 0:50.

SAY: The business gap is not a lack of data. The data exists, but it is spread across raw files, GPS traces, delivery attempts and route plans. What is missing is a repeatable way to turn that data into an early warning and then into action.

We set three outcomes. First, see risk earlier: a probability of failure for an attempt, using pre-departure features. Second, act on the places that matter: spatial evidence that shows where failures cluster. Third, prove it: a pipeline that another person can rebuild, validate and audit.

That third outcome is why the project is cloud-oriented. We are not just demonstrating an algorithm; we are demonstrating reproducible infrastructure around it. The system should run the same way on another machine, with the same versions, the same storage layout and the same verification points.

Those three outcomes drive the scope on the next slide.""",
    4: """TIMING: 0:40.

SAY: We deliberately constrained the scope so that we could finish and verify an end-to-end system rather than a collection of unfinished ideas.

In scope: the batch data pipeline, geospatial enrichment with Spark and Sedona, a tabular failure-risk model, a prediction API, a driver and operations interface, MongoDB history, and a containerised deployment.

Out of scope: live traffic and weather, a real driver mobile app, causal claims about why failures happen, authentication and production SLAs, and any heavy optimisation of the model. Those are important, but they are next steps, not this semester's deliverable.

The next slide explains the method we used to keep those boundaries honest.""",
    5: """TIMING: 1:30.

SAY: Our methodology was phase-gated, data-first and reproducible.

Phase-gated means every phase had a deliverable and a verification step before we moved on. Phase 1 fixed the contract and architecture. Phase 2 built the containerised infrastructure. Phase 3 produced clean data products. Phase 4 did the geospatial processing. Phase 5 trained the model. Phase 6 served it. Phase 7 integrated everything into containers.

Data-first means we did not start with a model. We started with schemas, lineage, validation and a clear label. The data products had to pass validation before training. The geospatial features had to exclude the failure label so that the model could not cheat.

Reproducible means the same commands rebuild the system. Every phase is documented in the project journal, and the important checks are automated: 41 out of 41 data validation checks pass, healthchecks gate service startup, and a live prediction is persisted to MongoDB.

The phase gates are the defence. If someone asks how we know it works, the answer is not 'the notebook ran'; it is 'the deliverable was verified at each gate'.""",
    6: """TIMING: 1:45.

SAY: This is the system in one view. There are five layers.

The sources are the lecturer-provided delivery data plus generated complementary data for agents, routes, GPS traces and attempts. Those land in MinIO, which is our S3-compatible object store with separate raw, processed and models buckets. Raw data is never overwritten. Processed data is typed Parquet. Models are versioned artifacts.

Spark and Sedona run the batch geospatial work. Spark handles the distributed processing; Sedona gives us spatial functions and joins. The same batch layer trains the Spark MLlib model.

FastAPI is the online layer. It loads the trained model, exposes health, prediction and history endpoints, and writes prediction records to MongoDB. React and nginx provide the user interface. nginx proxies /api to the backend, so the browser only talks to one origin.

Everything sits on the Docker bridge network lastmile-net and resolves by service name: minio, mongo, backend, spark-master. Only the frontend port 3001 is user-facing. That separation is deliberate: batch processing is in the processing profile, while the demo path is lightweight and always available.""",
    7: """TIMING: 1:15.

SAY: The infrastructure is cloud-native by construction, even though it runs locally with Docker Compose.

One command brings up the stack: frontend, backend, MinIO, MongoDB, the bucket bootstrap and the model bootstrap. Healthchecks ensure that dependent services wait for the services they need. Named volumes preserve MinIO and MongoDB state across restarts. Configuration is externalised through .env, including ports and credentials.

We use profiles to separate the always-on application from the heavy Spark cluster. That means the demo does not require a Spark master and worker to be running. The pipeline can still be started when needed.

The images are real: backend 835 megabytes, frontend 69.3 megabytes, spark-jobs 1.26 gigabytes. The difference is the JVM, Spark and Python dependencies in the processing image.

Why not Kubernetes? For this scope, Compose demonstrates the same principles without adding cluster operations. The design is portable: the same containers could move to a managed platform later. The trade-off is that we do not get autoscaling, multi-node scheduling or production-grade orchestration.

Photo: Unsplash.""",
    8: """TIMING: 1:05.

SAY: The data layer follows a medallion-style separation, but with explicit validation gates.

Raw is immutable: the original lecturer CSV, the synthetic complementary files, the schemas and the manifests. Processed is typed Parquet: 43,739 cleaned delivery rows, 46,383 delivery attempts, 1,030,497 GPS points, routes and agents. Models is the trained artifact.

The numbers that matter for the geospatial phase are 42,583 geo-valid attempts and 17,545 routes. Not every attempt has usable geometry, so the geospatial layer explicitly reports what it could reconstruct.

Validation is not decorative: 41 out of 41 checks pass, and Spark reads every processed table both locally and from MinIO over S3A. Synthetic records carry is_synthetic = 1, so the original data is never confused with generated data.

MinIO is the data lake. MongoDB is not the data lake; it is the application state store for prediction history. Keeping those roles separate avoids a common design mistake.

Object storage also gives us a clean path to cloud: the same S3 API works locally and in a managed object store.""",
    9: """TIMING: 1:15.

SAY: The geospatial phase is where the raw GPS noise becomes usable evidence.

We start with 1,030,497 GPS points. Spark and Sedona convert consecutive points into 987,914 segments with distance, duration, speed and bearing. From those segments we reconstruct 42,583 attempt trajectories and 17,545 route trajectories. We then aggregate to 145 zones and identify 40 failure hotspots.

The hotspot rule is explicit: a 5 kilometre radius and a minimum of 10 primary attempts. That minimum matters because a zone with two attempts and one failure is not a reliable hotspot.

The most important engineering decision is the leakage guard. The attempt-level spatial feature table contains only pre-departure geometry, planned route and zone-density fields. It excludes the failure label and excludes post-attempt trajectory features. The label is joined later, only for training and evaluation. Without that guard, the model could learn from information that would not exist at prediction time.

Also note the distinction: hotspots are descriptive, all-time statistics for operations. The model is the attempt-level predictor. They answer different questions.""",
    10: """TIMING: 1:20.

SAY: This map is the 'where' layer. Across 145 zones, 40 are hotspots: 18 Critical and 22 High. The overall primary failure rate is 17.77 percent.

The visual is deliberately simple. Zone centroids are coloured by failure rate. The larger markers are the hotspots, sized by hotspot score, and the top five are labelled with zone and failure rate. The takeaway is concentration: failures are not uniformly spread.

Operationally, this supports triage. A supervisor can prioritise dispatch support, route redesign or customer-contact checks in the critical zones. It can also guide where to collect better data.

But we have to be careful with interpretation. These are descriptive clusters, not causal explanations. A high failure rate could reflect customer behaviour, building access, route density or data quality. A small zone with few attempts can look extreme by chance. That is why the minimum-attempt rule exists.

The map answers 'where is risk concentrated'. The model tries to answer 'which attempt, given its pre-departure context, is riskier'.""",
    11: """TIMING: 1:05.

SAY: The model is deliberately modest and explainable in scope. We use a Gradient Boosted Trees classifier from Spark MLlib.

There are ten pre-departure features: store-to-drop distance, zone attempt count, zone primary attempts, cell area, zone attempt density, zone primary density, route stop count, planned route distance, planned route duration and the synthetic-data flag.

We use an 80/20 split: 34,163 training rows and 8,420 test rows. The saved model is about 0.07 megabytes. GBT is a good fit for tabular data with non-linear interactions, and it does not require the heavy preprocessing of a neural network. It is also available directly in Spark MLlib, so it fits the existing batch stack.

The important point is what is absent. We do not use post-attempt GPS trajectories as features. We do not use the failure label or anything derived from it. The label is joined only after the feature table is built.

That is why the model is a genuine pre-departure predictor rather than a reconstruction of what already happened.""",
    12: """TIMING: 1:00.

SAY: The results are honest, and they are mixed.

On the held-out test set, PR-AUC is 0.214. The positive-class rate is 0.1777, so the model is about 20 percent better than the naive positive-rate baseline on that metric. ROC-AUC is 0.573 against 0.5 for random ranking. That is a modest signal, not a production-grade win.

We deliberately do not lead with accuracy. With a 17.8 percent positive rate, a model that predicts 'no failure' every time would already be about 82 percent accurate, which tells us almost nothing about the risky attempts.

So the correct interpretation is: the model ranks slightly better than chance and better than the base rate on PR-AUC, but it is not strong enough to automate decisions. It is a triage signal. It needs better features, temporal validation and calibration before anyone should rely on it operationally.

We think presenting that honestly is more valuable than overselling a weak metric.""",
    13: """TIMING: 3:00. HANDOFF: Ivana and Eweh share the live walkthrough.

SAY: This is the only demo slide. Everything else is explanation; here we show the running system. We will not rerun the heavy pipeline because that would take too long and add risk. We will show the artifacts and the live request path.

STEP 1: docker compose ps. Show that frontend, backend, MinIO and MongoDB are healthy. Then hit /health and confirm model_loaded and spark_ready.

STEP 2: Open MinIO at localhost:9001. Show the raw, processed and models buckets. Point out the size separation: raw about 112 megabytes, processed about 201 megabytes, models about 180 kilobytes. Open the model prefix to show the Spark MLlib artifact.

STEP 3: Open MongoDB on 27018 or show /history. Explain that predictions are persisted to lastmile.predictions. We verified that a prediction round-trips through the API and appears in history.

STEP 4: If the Spark profile is running, open localhost:8080 and show the master UI. If it is not running, say so and explain that it is optional for the demo; the batch artifacts already exist.

STEP 5: Open the app at localhost:3001. Submit a prediction and show the probability and risk band. Then refresh history and show the new row. The verification request returned probability_failure 0.2181 and risk_band Low.

FALLBACK: If anything fails, stay calm. Show /health and the existing history, then explain what the failing layer is. Do not debug live. The deck already contains the evidence.""",
    14: """TIMING: 1:00.

SAY: The evidence that the system is complete is not just the slides. We have 41 out of 41 data validation checks passing. The services are healthy. The frontend responds with HTTP 200. A live prediction was written to MongoDB and returned through /history. The model is baked into the backend image and mirrored into MinIO.

The operational value is in four places. First, earlier triage: a risk score before departure. Second, spatial prioritisation: critical hotspots for supervisors. Third, auditability: raw, processed and model artifacts are separated and reproducible. Fourth, deployability: the stack is containerised and configurable.

We are not claiming a measured cost saving. To claim that properly, we would need a controlled pilot and business outcome data. What we can claim is a working decision-support prototype with a verified end-to-end path.

That distinction matters for the defence. We are showing engineering evidence, not marketing numbers.""",
    15: """TIMING: 0:45.

SAY: The limitations are clear. The ROC-AUC is modest. The GPS data is partly synthetic. The hotspots are descriptive, not causal. We do not ingest live traffic or weather. The pipeline is batch, not streaming. Authentication, rate limiting and monitoring are not production-grade. The deployment is single-node Compose, not a highly available cluster.

The next steps follow directly. Use a temporal train/test split to test forward performance. Add real telematics, traffic and weather. Monitor drift and calibration. Integrate the risk score into dispatch. Add auth, observability and a managed container platform. Collect outcome data for a proper pilot.

The point is that the system has a credible path from academic prototype to production, but it is not pretending to be there yet.""",
    16: """TIMING: 0:30.

SAY: Three things to remember. First, this is a cloud-native pipeline: MinIO, Spark and Sedona, Spark MLlib, FastAPI, MongoDB, React and nginx, all containerised and reproducible. Second, the spatial layer gives operations a clear view of where failure risk concentrates. Third, the model is honest: modest performance, but a real pre-departure signal and a clear improvement path.

The system is complete and verified end to end. We are happy to take questions, and we can return to the live demo if you want to see a specific layer again.

Thank you.""",
}
