"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.executorStoreProvider = executorStoreProvider;
exports.createExecutorPersistence = createExecutorPersistence;
const executorPersistenceSql_1 = require("./executorPersistenceSql");
function executorStoreProvider(env) {
    const connectionString = (env['EXECUTOR_SQL_CONNECTION_STRING'] ?? env['KORENET_SQL_CONNECTION_STRING'] ?? '').trim();
    if (/^postgres(ql)?:\/\//i.test(connectionString)) {
        throw new Error('Executor persistence is Azure SQL only; postgres:// connections are not supported');
    }
    if (/(^|;)\s*(Server|Data Source)\s*=/i.test(connectionString))
        return 'sqlserver';
    throw new Error('Executor database connection must be an ADO.NET sqlserver connection string');
}
function createExecutorPersistence(env, onIdleError) {
    executorStoreProvider(env);
    return (0, executorPersistenceSql_1.createSqlExecutorPersistence)(env, onIdleError);
}
//# sourceMappingURL=executorPersistence.js.map