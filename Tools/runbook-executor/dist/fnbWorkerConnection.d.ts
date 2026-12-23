export declare function buildFnbWorkerKubeconfig(document: unknown, tokenFilePath: string): {
    apiVersion: string;
    kind: string;
    clusters: {
        name: string;
        cluster: {
            server: string;
            'certificate-authority-data': string;
        };
    }[];
    contexts: {
        name: string;
        context: {
            cluster: string;
            user: string;
            namespace: string;
        };
    }[];
    'current-context': string;
    users: {
        name: string;
        user: {
            exec: {
                apiVersion: string;
                command: string;
                interactiveMode: string;
                provideClusterInfo: boolean;
                args: string[];
            };
        };
    }[];
};
export declare function withFnbWorkerConnection<T>(env: NodeJS.ProcessEnv, work: (connectionEnv: NodeJS.ProcessEnv) => Promise<T>): Promise<T>;
//# sourceMappingURL=fnbWorkerConnection.d.ts.map