-- Credenciais de desenvolvimento para a demonstração local.
CREATE ROLE prefect LOGIN PASSWORD 'prefect_local';
CREATE DATABASE prefect OWNER prefect;
REVOKE CONNECT ON DATABASE prefect FROM PUBLIC;

CREATE ROLE analitico LOGIN PASSWORD 'analitico_local';
CREATE DATABASE analitico OWNER analitico;
REVOKE CONNECT ON DATABASE analitico FROM PUBLIC;
