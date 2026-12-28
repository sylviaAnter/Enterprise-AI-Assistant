-- Execute once in SSMS, connected to a development SQL Server, as a DBA.
-- This is fictional data; no organization data is included.
IF DB_ID(N'EnterpriseAssistantDemo') IS NULL
    EXEC(N'CREATE DATABASE EnterpriseAssistantDemo');
GO
USE EnterpriseAssistantDemo;
GO
IF OBJECT_ID(N'dbo.Statistics', N'U') IS NULL
CREATE TABLE dbo.Statistics (
    metric_key nvarchar(40) NOT NULL,
    [year] int NOT NULL,
    [value] decimal(18,2) NOT NULL,
    unit nvarchar(12) NOT NULL,
    access_level nvarchar(10) NOT NULL CHECK (access_level IN ('public','staff')),
    CONSTRAINT PK_Statistics PRIMARY KEY(metric_key,[year])
);
GO
INSERT INTO dbo.Statistics(metric_key,[year],[value],unit,access_level)
SELECT v.k,v.y,v.val,v.u,v.a FROM (VALUES
('customers',2024,10000,'count','public'),('customers',2025,12800,'count','public'),
('churn',2024,400,'count','public'),('churn',2025,510,'count','public'),
('revenue',2024,5000000,'EGP','public'),('revenue',2025,6400000,'EGP','public'),
('expenses',2024,3300000,'EGP','staff'),('expenses',2025,4100000,'EGP','staff'),
('usage',2024,21000,'count','public'),('usage',2025,27500,'count','public'),
('uptime',2024,99.1,'%','public'),('uptime',2025,99.6,'%','public')
) v(k,y,val,u,a)
WHERE NOT EXISTS(SELECT 1 FROM dbo.Statistics s WHERE s.metric_key=v.k AND s.[year]=v.y);
GO
CREATE OR ALTER VIEW dbo.v_assistant_statistics AS
SELECT metric_key,[year],[value],unit,access_level FROM dbo.Statistics;
GO
-- DBA: create your dedicated application login/user separately (Windows or SQL auth).
-- Grant only SELECT ON dbo.v_assistant_statistics to that user, never db_owner.
-- For production, enforce per-user policies/RLS or separate restricted views
-- in addition to application filtering. No login/password is created here.
