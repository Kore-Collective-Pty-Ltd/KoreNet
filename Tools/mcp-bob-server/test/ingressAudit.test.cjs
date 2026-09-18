const {test}=require('node:test');
const assert=require('node:assert/strict');
const {classifyIngressInventory}=require('../dist/ingressAudit');
const meta=(name,namespace='default')=>({name,namespace});
function ingress(name,service='web',port=80){return {metadata:meta(name),spec:{ingressClassName:'nginx',rules:[{host:'admin.korenet.cloud',http:{paths:[{path:'/',pathType:'Prefix',backend:{service:{name:service,port:{number:port}}}}]}}]}};}
const services={items:[{metadata:meta('web'),spec:{ports:[{port:80}]}}]};
const slices={items:[{metadata:{...meta('web-one'),labels:{'kubernetes.io/service-name':'web'}},endpoints:[{addresses:['10.0.0.1'],conditions:{ready:true}}]}]};
test('reports duplicate owners and validates backend endpoints',()=>{
  const report=classifyIngressInventory({items:[ingress('one'),ingress('two')]},services,slices);
  assert.equal(report.overlaps[0].classification,'DUPLICATE_ROUTE');
  assert.equal(report.routes[0].status,'BACKEND_PRESENT');
});
test('separates missing services, wrong ports and endpoint absence',()=>{
  const report=classifyIngressInventory({items:[ingress('one','absent'),ingress('two','web',8080),ingress('three')]},services,{items:[]});
  assert.deepEqual(report.routes.map(route=>route.status),['MISSING_SERVICE','SERVICE_PORT_MISMATCH','ENDPOINTS_UNKNOWN']);
});
test('does not classify configured authentication as a failure',()=>{
  const resource=ingress('one');resource.metadata.annotations={'nginx.ingress.kubernetes.io/auth-url':'https://auth.korenet.cloud/verify'};
  const report=classifyIngressInventory({items:[resource]},services,slices);
  assert.equal(report.routes[0].authenticationConfigured,true);
  assert.equal(report.routes[0].status,'BACKEND_PRESENT');
});
test('ExternalName services can omit ports and are explicitly unverified',()=>{
  const report=classifyIngressInventory({items:[ingress('one')]},{items:[{metadata:meta('web'),spec:{type:'ExternalName',externalName:'other.default.svc.cluster.local'}}]},{items:[]});
  assert.equal(report.routes[0].status,'EXTERNAL_BACKEND_UNVERIFIED');
});
test('empty EndpointSlices never count as healthy',()=>{
  const report=classifyIngressInventory({items:[ingress('one')]},services,{items:[{metadata:{...meta('empty'),labels:{'kubernetes.io/service-name':'web'}},endpoints:null}]});
  assert.equal(report.routes[0].status,'NO_READY_ENDPOINTS');
});