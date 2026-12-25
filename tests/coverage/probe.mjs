import load from './occt.mjs'

export const start = () => load({ print: () => {}, printErr: () => {} })

export function exercise(module) {
  const fs = module.FS
  fs.chdir('/inputs')
  try {
    const error = module.runCoverage()
    if (error) throw new Error(error)
    const outputs = {}
    for (const ext of ['igs', 'stl', 'obj', 'gltf', 'bin', 'glb']) {
      outputs[ext] = fs.readFile('result.' + ext)
    }
    return {outputs, passed: ['TKFillet', 'TKFeat', 'TKOffset', 'TKXMesh', 'TKRWMesh',
      'TKDEIGES', 'TKDESTL', 'TKDEOBJ', 'TKDEGLTF']}
  } finally {
    for (const file of fs.readdir('.')) if (file !== '.' && file !== '..') fs.unlink(file)
    fs.chdir('/')
  }
}
export { exercise as block }
