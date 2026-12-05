"""Inventory real generated imports and conservative direct startup calls."""
import collections
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent
generated = root / 'game/generated/default'
imports = collections.Counter()
for path in generated.glob('ufc3_funcs.*.h'):
    imports.update(set(re.findall(r'DECLARE_REX_FUNC\(__imp__(\w+)\)', path.read_text(encoding='utf-8'))))
graph = {}
indirect = set()
marker = re.compile(r'DEFINE_REX_FUNC\((\w+)\)\s*\{')
call = re.compile(r'^\s*([A-Za-z_]\w*)\(ctx, base\);', re.M)
for path in generated.glob('*_recomp.*.cpp'):
    text = path.read_text(encoding='utf-8')
    functions = list(marker.finditer(text))
    for i, found in enumerate(functions):
        end = functions[i + 1].start() if i + 1 < len(functions) else len(text)
        body = text[found.end():end]
        name = found.group(1)
        graph[name] = sorted(set(call.findall(body)))
        if 'REX_CALL_INDIRECT' in body: indirect.add(name)
if 'xstart' not in graph: raise SystemExit('Generated entrypoint not found')
queue = collections.deque([('xstart', 0)])
visited = {}
startup_imports = {}
while queue:
    name, depth = queue.popleft()
    if name in visited: continue
    visited[name] = depth
    if depth >= 5: continue
    for target in graph.get(name, []):
        if target.startswith('__imp__'):
            startup_imports.setdefault(target.removeprefix('__imp__'), depth + 1)
        elif target in graph:
            queue.append((target, depth + 1))
exports = collections.defaultdict(list)
stubs = collections.defaultdict(list)
sdk = root / 'external/rexglue-source/rexglue-sdk-0.10.0'
for path in (sdk / 'src/kernel').rglob('*.cpp'):
    content = path.read_text(encoding='utf-8')
    names = re.findall(r'REX_EXPORT\(__imp__(\w+)\s*,', content)
    names += re.findall(r'REX_HOOK_RAW\(__imp__(\w+)\)', content)
    for name in names:
        exports[name].append(path.relative_to(sdk).as_posix())
    for name in re.findall(r'REX_EXPORT_STUB\(__imp__(\w+)\)', content):
        stubs[name].append(path.relative_to(sdk).as_posix())
report = {
    'generated_functions': len(graph), 'required_named_imports': len(imports),
    'entrypoint': 'xstart', 'direct_startup_depth_limit': 5,
    'direct_startup_functions_visited': len(visited),
    'startup_imports': [{'name': name, 'minimum_direct_depth': depth} for name, depth in sorted(startup_imports.items(), key=lambda p:(p[1],p[0]))],
    'imports': [{'name': name, 'referencing_units': imports[name], 'sdk_export_source_candidates': exports.get(name, []), 'sdk_stub_declarations': stubs.get(name, [])} for name in sorted(imports)],
    'imports_with_sdk_stub_declaration': sorted(set(imports) & stubs.keys()),
    'imports_without_sdk_source_candidate': sorted(set(imports) - exports.keys() - stubs.keys()),
    'startup_functions_with_indirect_calls': sorted(set(visited) & indirect),
    'limitations': 'Conservative static direct-call graph; conditional branches included, indirect targets not expanded. SDK source candidates do not establish functional correctness or Horizon integration. No imports are stubbed or executed by this audit.',
    'kernel_state_integrated': False, 'game_entrypoint_executed': False,
}
(root / 'reports/guest-kernel-dependencies.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps({key: report[key] for key in ['generated_functions','required_named_imports','direct_startup_functions_visited','imports_with_sdk_stub_declaration','imports_without_sdk_source_candidate']},indent=2))
