# KoreNet Production Deployment Report

**Deployment Date:** Tue, Sep 23, 2025 11:15:40 PM
**Cluster:** akskoreneet
**Namespace:** korenet
**Subscription:** 5ebb02ce-71f3-409b-91d3-e33bd7352b03

## Deployment Summary

- ✅ Prerequisites validated
- ✅ AKS context configured
- ✅ Namespace and RBAC setup
- ✅ Container registry access configured
- ✅ Certificate manager installed
- ✅ Ingress controller installed
- ✅ Monitoring stack deployed
- ✅ Application secrets created
- ✅ KoreNet application deployed
- ✅ Networking configured
- ✅ CI/CD integration setup
- ✅ Deployment validated

## Deployed Services

### Microservices
fabric-data                  <none>   <none>   2025-09-21T10:18:24Z
globalmesh                   1        1        2025-09-18T09:22:17Z
koreid                       <none>   <none>   2025-09-18T06:08:53Z
korenet-admin                <none>   <none>   2025-09-21T08:35:33Z
korenet-api                  <none>   <none>   2025-09-22T03:01:31Z
korenet-atomicswap           2        2        2025-09-21T08:35:33Z
korenet-bitcoin-node         <none>   <none>   2025-09-21T08:35:33Z
korenet-bitcoin-service      <none>   <none>   2025-09-21T08:35:33Z
korenet-charts               <none>   <none>   2025-09-21T08:35:33Z
korenet-compliance           <none>   <none>   2025-09-21T08:35:33Z
korenet-controlcenter        <none>   <none>   2025-09-21T08:35:33Z
korenet-cryptohost-service   <none>   <none>   2025-09-21T08:35:33Z
korenet-docs                 <none>   <none>   2025-09-21T08:35:33Z
korenet-fabric-data          2        2        2025-09-21T08:35:33Z
korenet-flashloan            <none>   <none>   2025-09-21T08:35:33Z
korenet-flashmint            <none>   <none>   2025-09-21T08:35:33Z
korenet-governance           <none>   <none>   2025-09-21T08:35:33Z
korenet-isdo                 <none>   <none>   2025-09-21T08:35:33Z
korenet-keymanager           2        2        2025-09-21T08:35:33Z
korenet-korebridge           <none>   <none>   2025-09-21T08:35:33Z
korenet-koredoctor           <none>   <none>   2025-09-21T08:35:33Z
korenet-korehq               <none>   <none>   2025-09-21T08:35:33Z
korenet-koreid               <none>   <none>   2025-09-21T08:35:33Z
korenet-koreledger           <none>   <none>   2025-09-21T08:35:33Z
korenet-korenet-v13-api      <none>   <none>   2025-09-21T08:35:33Z
korenet-korenow              3        3        2025-09-21T08:35:33Z
korenet-koreoracle           <none>   <none>   2025-09-21T08:35:33Z
korenet-korepulse            <none>   <none>   2025-09-21T08:35:33Z
korenet-korerouter           <none>   <none>   2025-09-21T08:35:33Z
korenet-koretunnel           1        1        2025-09-21T08:35:33Z
korenet-korevalues           <none>   <none>   2025-09-21T08:35:33Z
korenet-korevault-api        <none>   <none>   2025-09-21T08:35:33Z
korenet-korevault-master     1        1        2025-09-21T08:35:33Z
korenet-korevault-worker     <none>   <none>   2025-09-21T08:35:33Z
korenet-lick                 <none>   <none>   2025-09-21T08:35:33Z
korenet-mesh                 <none>   <none>   2025-09-21T08:35:33Z
korenet-onekore              <none>   <none>   2025-09-21T08:35:33Z
korenet-quest                <none>   <none>   2025-09-21T08:35:33Z
korenet-security             <none>   <none>   2025-09-21T08:35:33Z
korenet-smartcontract        <none>   <none>   2025-09-21T08:35:33Z
korenet-stablecoin           <none>   <none>   2025-09-21T08:35:33Z
korenet-treasury             <none>   <none>   2025-09-21T08:35:33Z
korenet-unify                <none>   <none>   2025-09-21T08:35:33Z
koreoracle                   <none>   <none>   2025-09-18T06:12:22Z
korepay-server               <none>   <none>   2025-09-18T17:13:53Z
korepulse                    <none>   <none>   2025-09-18T06:10:32Z
korevalues                   <none>   <none>   2025-09-18T06:11:28Z
lick                         <none>   <none>   2025-09-22T04:16:25Z
stripehook                   <none>   <none>   2025-09-18T06:14:35Z

### Services
cm-acme-http-solver-qzxcq    NodePort    10.0.68.232    <none>   8089
fabric-data                  ClusterIP   10.0.69.25     <none>   5001,50051
globalmesh                   ClusterIP   10.0.112.192   <none>   80
koreid                       ClusterIP   10.0.97.108    <none>   5005
korenet-admin                ClusterIP   10.0.226.196   <none>   80
korenet-api                  ClusterIP   10.0.23.44     <none>   80
korenet-atomicswap           ClusterIP   10.0.11.244    <none>   80
korenet-bitcoin-node         ClusterIP   10.0.186.138   <none>   8332,8333
korenet-bitcoin-service      ClusterIP   10.0.108.21    <none>   80
korenet-charts               ClusterIP   10.0.185.191   <none>   5020
korenet-compliance           ClusterIP   10.0.160.68    <none>   5013
korenet-controlcenter        ClusterIP   10.0.216.8     <none>   80
korenet-cryptohost-service   ClusterIP   10.0.15.202    <none>   80
korenet-docs                 ClusterIP   10.0.22.50     <none>   5019
korenet-fabric-data          ClusterIP   10.0.9.13      <none>   80
korenet-flashloan            ClusterIP   10.0.210.140   <none>   80
korenet-flashmint            ClusterIP   10.0.142.64    <none>   80
korenet-governance           ClusterIP   10.0.10.179    <none>   5012
korenet-isdo                 ClusterIP   10.0.65.238    <none>   80
korenet-keymanager           ClusterIP   10.0.163.165   <none>   5016
korenet-korebridge           ClusterIP   10.0.115.184   <none>   80
korenet-koredoctor           ClusterIP   10.0.114.230   <none>   80
korenet-korehq               ClusterIP   10.0.211.167   <none>   80
korenet-koreid               ClusterIP   10.0.227.140   <none>   5002
korenet-koreledger           ClusterIP   10.0.184.241   <none>   80
korenet-korenet-v13-api      ClusterIP   10.0.7.146     <none>   80
korenet-korenow              ClusterIP   10.0.234.81    <none>   80
korenet-koreoracle           ClusterIP   10.0.73.129    <none>   80
korenet-korepulse            ClusterIP   10.0.242.31    <none>   5005
korenet-korerouter           ClusterIP   10.0.219.29    <none>   80
korenet-koretunnel           ClusterIP   10.0.152.88    <none>   80
korenet-korevalues           ClusterIP   10.0.20.225    <none>   5003
korenet-korevault-api        ClusterIP   10.0.247.56    <none>   80
korenet-korevault-master     ClusterIP   10.0.23.133    <none>   80
korenet-korevault-worker     ClusterIP   10.0.248.198   <none>   80
korenet-lick                 ClusterIP   10.0.190.98    <none>   5004
korenet-mesh                 ClusterIP   10.0.27.21     <none>   80
korenet-onekore              ClusterIP   10.0.106.237   <none>   80
korenet-postgresql           ClusterIP   10.0.64.85     <none>   5432
korenet-postgresql-hl        ClusterIP   None           <none>   5432
korenet-quest                ClusterIP   10.0.238.101   <none>   8080
korenet-rabbitmq             ClusterIP   10.0.69.208    <none>   5672,4369,25672,15672
korenet-rabbitmq-headless    ClusterIP   None           <none>   4369,5672,25672,15672
korenet-redis-headless       ClusterIP   None           <none>   6379
korenet-redis-master         ClusterIP   10.0.137.23    <none>   6379
korenet-redis-replicas       ClusterIP   10.0.169.218   <none>   6379
korenet-security             ClusterIP   10.0.149.224   <none>   5014
korenet-smartcontract        ClusterIP   10.0.119.146   <none>   80
korenet-stablecoin           ClusterIP   10.0.201.69    <none>   5006
korenet-treasury             ClusterIP   10.0.119.2     <none>   80
korenet-unify                ClusterIP   10.0.137.63    <none>   5017
koreoracle                   ClusterIP   10.0.21.199    <none>   5008
korepay-server-service       ClusterIP   10.0.157.58    <none>   80
korepulse                    ClusterIP   10.0.100.152   <none>   5006
korevalues                   ClusterIP   10.0.121.252   <none>   5007
lick                         ClusterIP   10.0.41.135    <none>   5003
postgresql                   ClusterIP   10.0.142.183   <none>   5432
postgresql-hl                ClusterIP   None           <none>   5432
rrr-ecosystem-service        ClusterIP   10.0.69.180    <none>   80
sahara-sands-service         ClusterIP   10.0.174.108   <none>   80
stripehook                   ClusterIP   10.0.14.197    <none>   3000

### Ingress
cm-acme-http-solver-lz9vs    <none>                               v13api.korenet.cloud                                                                                                                                        10.224.0.179
globalmesh-dashboard         nginx                                globalmesh.korenet.cloud                                                                                                                                    10.224.0.179
korenet-admin                nginx                                admin.korenet.cloud                                                                                                                                         10.224.0.179
korenet-api                  nginx                                api.korenet.cloud,hooks.korenet.cloud,openbanking.korenet.cloud,settlement.korenet.cloud,api.korecollective.co.za,auth.korenet.cloud,fabric.korenet.cloud   10.224.0.179
korenet-api-ingress          <none>                               api.korenet.local                                                                                                                                           10.224.0.179
korenet-bitcoin-service      nginx                                bitcoin.korenet.cloud                                                                                                                                       10.224.0.179
korenet-controlcenter        nginx                                admin.korenet.cloud,payments.korenet.cloud,control.korenet.cloud,command.korenet.cloud                                                                      10.224.0.179
korenet-cryptohost-service   nginx                                btc.korenet.cloud                                                                                                                                           10.224.0.179
korenet-fabric-data          nginx                                fabric-data.korenet.cloud                                                                                                                                   10.224.0.179
korenet-koredoctor           nginx                                doctor.korenet.cloud                                                                                                                                        10.224.0.179
korenet-korehq               nginx                                korehq.korenet.cloud                                                                                                                                        10.224.0.179
korenet-koreledger           nginx                                ledger.korenet.cloud                                                                                                                                        10.224.0.179
korenet-korenet-v13-api      nginx                                v13api.korenet.cloud                                                                                                                                        10.224.0.179
korenet-korenow              nginx                                korenow.korenet.cloud                                                                                                                                       10.224.0.179
korenet-korevault-api        nginx                                vault.korenet.cloud                                                                                                                                         10.224.0.179
korenet-korevault-master     nginx                                korevault.korenet.cloud                                                                                                                                     10.224.0.179
korenet-onekore              nginx                                one.korenet.cloud                                                                                                                                           10.224.0.179
korenet-treasury             nginx                                koretreasury.korenet.cloud                                                                                                                                  10.224.0.179
korepay-server-ingress       <none>                               blockchain.korenet.cloud                                                                                                                                       10.224.0.179
sahara-sands-ingress         webapprouting.kubernetes.azure.com   sahara.korenet.cloud,rrr.korenet.cloud                                                                                                                      4.246.237.205

## Access Information

- **API Endpoint:** https://api.korenet.local
- **Monitoring:** Access via kubectl port-forward to Grafana
- **Logs:** Available via kubectl logs or Azure Monitor

## Next Steps

1. Configure DNS records for the ingress IP
2. Set up monitoring alerts
3. Configure backup schedules
4. Review and adjust resource limits
5. Set up disaster recovery procedures

## Log Files

- **Deployment Log:** /c/Users/bryan/OneDrive - Kore Collective Pty Ltd/4 ONE 7 CONTENT/Documents 1/GitHub/KoreNet/deployment-20250923_225202.log
- **Test Results:** Available in test execution output

---
*Report generated by KoreNet Production Deployment Script*
