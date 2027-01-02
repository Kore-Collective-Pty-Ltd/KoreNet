-- Local development only. Production migrations are separately governed.
IF DB_ID(N'KoreNetProd') IS NULL CREATE DATABASE [KoreNetProd];
GO
