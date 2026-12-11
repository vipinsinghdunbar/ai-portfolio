-- One database per service. Least-privilege roles are created by migrations per app.
CREATE DATABASE litellm;
CREATE DATABASE langfuse;
CREATE DATABASE onboarding;
CREATE DATABASE gate;
CREATE DATABASE planner;
CREATE DATABASE mlflow;
\c onboarding
CREATE EXTENSION IF NOT EXISTS vector;
\c gate
CREATE EXTENSION IF NOT EXISTS vector;
