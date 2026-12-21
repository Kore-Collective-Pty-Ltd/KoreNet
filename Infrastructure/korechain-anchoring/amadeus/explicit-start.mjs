import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const compilerRequire = createRequire(process.argv[1]);
const { default: binaryen } = await import(pathToFileURL(compilerRequire.resolve('binaryen')).href);

export default class ExplicitStart {
  afterCompile(module) {
    const startExport = module.getExport('runtimeStart');
    if (!startExport) throw new Error('Build requires --exportStart runtimeStart');
    const startName = binaryen.getExportInfo(startExport).value;
    for (const name of ['configure', 'submit', 'get', 'latest']) {
      const exported = module.getExport(name);
      if (!exported) throw new Error(`Missing contract export: ${name}`);
      const internalName = binaryen.getExportInfo(exported).value;
      const original = binaryen.getFunctionInfo(module.getFunction(internalName));
      const parameters = binaryen.expandType(original.params);
      const wrapperName = `initialized_${name}`;
      module.addFunction(wrapperName, original.params, original.results, [],
        module.block(null, [
          module.call(startName, [], binaryen.none),
          module.call(internalName, parameters.map((type, index) => module.local.get(index, type)), original.results),
        ], original.results));
      module.removeExport(name);
      module.addFunctionExport(wrapperName, name);
    }
    module.removeExport('runtimeStart');
    if (!module.validate()) throw new Error('Explicit-start transform produced invalid WASM');
  }
}