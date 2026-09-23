\getenv airflow_password AIRFLOW_DB_PASSWORD
\getenv warehouse_password WAREHOUSE_DB_PASSWORD
\getenv metabase_password METABASE_DB_PASSWORD

CREATE USER airflow WITH PASSWORD :'airflow_password';
CREATE DATABASE airflow OWNER airflow;

CREATE USER warehouse WITH PASSWORD :'warehouse_password';
CREATE DATABASE warehouse OWNER warehouse;

CREATE USER metabase WITH PASSWORD :'metabase_password';
CREATE DATABASE metabase OWNER metabase;
