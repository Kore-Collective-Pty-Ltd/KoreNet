-- 152_vectormesh.sql — KoreNet VectorMesh brain-layer embeddings on Azure SQL.
--
-- Backs the read-only semantic-search surface of Tools/mcp-vectormesh-server
-- (defaults: fabric.vectormesh_embeddings, columns id/content/embedding) and is
-- populated by db/backfill/backfill_vectormesh_embeddings.py. Ported from the
-- PostgreSQL/pgvector migration db/migrations/20260719_vectormesh_brain_embeddings.sql
-- (public.vectormesh_embeddings, embedding vector(1536)).
--
-- The dimension is kept at 1536 (VECTOR(1536), float32). k-NN uses
-- VECTOR_DISTANCE('cosine' | 'euclidean' | 'dot', ...) ordered with TOP (k);
-- the pgvector HNSW index has no equivalent here (exact scan).
--
-- Idempotent. 010_consolidated.sql may already have created
-- fabric.vectormesh_embeddings with embedding NVARCHAR(MAX) and no defaults;
-- this script adds the missing defaults and converts embedding to VECTOR(1536)
-- in place, but ONLY when every stored value is a 1536-element JSON array
-- (otherwise it prints a WARNING and leaves the column unchanged — the server
-- still CASTs it to VECTOR(1536) at query time). Nothing is dropped.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'fabric')
    EXEC(N'CREATE SCHEMA [fabric]');
GO

IF OBJECT_ID(N'fabric.vectormesh_embeddings', N'U') IS NULL
CREATE TABLE fabric.vectormesh_embeddings (
    id          NVARCHAR(450)  NOT NULL,
    content     NVARCHAR(MAX)  NOT NULL,
    embedding   VECTOR(1536)   NULL,
    metadata    NVARCHAR(MAX)  NULL CONSTRAINT DF_vectormesh_embeddings_metadata DEFAULT (N'{}'),
    created_at  DATETIME2(6)   NOT NULL CONSTRAINT DF_vectormesh_embeddings_created_at DEFAULT (SYSUTCDATETIME()),
    updated_at  DATETIME2(6)   NOT NULL CONSTRAINT DF_vectormesh_embeddings_updated_at DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT PK_vectormesh_embeddings PRIMARY KEY (id),
    CONSTRAINT CK_vectormesh_embeddings_metadata_json CHECK (metadata IS NULL OR ISJSON(metadata) = 1)
);
GO

-- Missing defaults on a pre-existing (010_consolidated.sql) table.
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'fabric.vectormesh_embeddings') AND name = N'metadata' AND default_object_id = 0)
    ALTER TABLE fabric.vectormesh_embeddings ADD CONSTRAINT DF_vectormesh_embeddings_metadata DEFAULT (N'{}') FOR metadata;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'fabric.vectormesh_embeddings') AND name = N'created_at' AND default_object_id = 0)
    ALTER TABLE fabric.vectormesh_embeddings ADD CONSTRAINT DF_vectormesh_embeddings_created_at DEFAULT (SYSUTCDATETIME()) FOR created_at;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'fabric.vectormesh_embeddings') AND name = N'updated_at' AND default_object_id = 0)
    ALTER TABLE fabric.vectormesh_embeddings ADD CONSTRAINT DF_vectormesh_embeddings_updated_at DEFAULT (SYSUTCDATETIME()) FOR updated_at;
IF OBJECT_ID(N'fabric.CK_vectormesh_embeddings_metadata_json', N'C') IS NULL
    ALTER TABLE fabric.vectormesh_embeddings WITH NOCHECK ADD CONSTRAINT CK_vectormesh_embeddings_metadata_json
        CHECK (metadata IS NULL OR ISJSON(metadata) = 1);
GO

-- Convert a JSON-text embedding column to VECTOR(1536) when every value fits.
-- Dynamic SQL keeps this batch compilable whether or not the column is
-- already VECTOR.
IF EXISTS (
    SELECT 1
    FROM sys.columns c
    JOIN sys.types ty ON ty.user_type_id = c.user_type_id
    WHERE c.object_id = OBJECT_ID(N'fabric.vectormesh_embeddings') AND c.name = N'embedding' AND ty.name <> N'vector'
)
BEGIN
    DECLARE @bad BIGINT = 0;
    EXEC sp_executesql
        N'SELECT @n = COUNT_BIG(*) FROM fabric.vectormesh_embeddings
          WHERE embedding IS NOT NULL
            AND (CASE WHEN ISJSON(embedding) <> 1 THEN 1
                      WHEN (SELECT COUNT_BIG(*) FROM OPENJSON(embedding)) <> 1536 THEN 1
                      ELSE 0 END) = 1',
        N'@n BIGINT OUTPUT', @n = @bad OUTPUT;
    IF @bad = 0
        EXEC (N'ALTER TABLE fabric.vectormesh_embeddings ALTER COLUMN embedding VECTOR(1536) NULL');
    ELSE
        PRINT CONCAT(N'WARNING 152_vectormesh: ', @bad,
            N' embedding value(s) are not 1536-element JSON arrays; fabric.vectormesh_embeddings.embedding left unconverted. ',
            N'Repair them (re-run the backfill) and re-apply this script.');
END
GO
