"""Map direct calls and import families to anticipate title startup services.

This is an overapproximation: branches may not execute and indirect calls are
not resolved by this pass. It does not establish a complete boot sequence.
"""
from collections import defaultdict, deque
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
FUNC = re.compile(r'DEFINE_REX_FUNC\((\w+)\)\s*\{')
CALL = re.compile(r'\b((?:__imp__)?sub_[0-9A-Fa-f]{8}|(?:__imp__)?xstart|__imp__\w+)\(ctx, base\)')


def main():
    dependencies = json.loads((ROOT / 'reports/title-import-dependencies.json').read_text())['imports']
    imports = {row['name']: row for row in dependencies if row['type'] == 'kFunction'}
    selected = {row['name'] for row in json.loads((ROOT / 'reports/native-import-selection.json').read_text())['functions']}
    nodes = {}
    parents = defaultdict(set)
    source_digest = hashlib.sha256()
    for file in sorted((ROOT / 'game/generated/default').glob('ufc3_recomp*.cpp')):
        data = file.read_bytes()
        source_digest.update(file.name.encode()); source_digest.update(data)
        source = data.decode('utf-8')
        declarations = list(FUNC.finditer(source))
        for index, match in enumerate(declarations):
            body = source[match.end():declarations[index + 1].start() if index + 1 < len(declarations) else len(source)]
            calls = [m[1].removeprefix('__imp__') for m in CALL.finditer(body)]
            local = list(dict.fromkeys(name for name in calls if name not in imports))
            external = list(dict.fromkeys(name for name in calls if name in imports))
            nodes[match[1]] = {'source': file.relative_to(ROOT).as_posix(), 'calls': local,
                               'imports_in_source_order': external,
                               'indirect_call_sites': body.count('REX_CALL_INDIRECT_FUNC(')}
    for name, node in nodes.items():
        for called in node['calls']:
            parents[called].add(name)

    def traverse(roots, limit=None):
        reached = {name: [name] for name in roots if name in nodes}
        queue = deque(reached)
        while queue:
            name = queue.popleft()
            if limit is not None and len(reached[name]) > limit:
                continue
            for called in nodes[name]['calls']:
                if called in nodes and called not in reached:
                    reached[called] = reached[name] + [called]
                    queue.append(called)
        return reached

    reached = traverse(['xstart'])
    paths = {}
    for name, path in reached.items():
        for imported in nodes[name]['imports_in_source_order']:
            candidate = path + [imported]
            if imported not in paths or len(candidate) < len(paths[imported]):
                paths[imported] = candidate
    # The 0.44 trace reached a spinlock from the real GPU interrupt callback.
    candidates = [name for name, node in nodes.items() if 'RtlTryEnterCriticalSection' in node['imports_in_source_order']
                  and name.startswith('sub_') and int(name[4:], 16) <= 0x8273A948]
    current = max(candidates, key=lambda name: int(name[4:], 16))
    ancestors = {current: 0}
    queue = deque([current])
    while queue:
        name = queue.popleft()
        if ancestors[name] >= 3:
            continue
        for parent in sorted(parents[name]):
            if parent not in ancestors:
                ancestors[parent] = ancestors[name] + 1
                queue.append(parent)
    nearby = traverse(list(ancestors), limit=4)
    nearby_imports = defaultdict(list)
    for name in nearby:
        for imported in nodes[name]['imports_in_source_order']:
            nearby_imports[imported].append(name)
    users = []
    for name, row in imports.items():
        if name.startswith(('XamUser', 'XamShow', 'XamContent', 'XamSession')) or name in ('XamEnumerate', 'XamCreateEnumeratorHandle'):
            callers = [fn for fn, node in nodes.items() if name in node['imports_in_source_order']]
            users.append({'name': name, 'ordinal': row['ordinal'], 'bound': name in selected,
                          'sdk_stub_only': bool(row.get('sdk_stub_declarations')),
                          'direct_callers': callers, 'near_current_path': name in nearby_imports,
                          'static_path_from_xstart': paths.get(name)})
    report = {'functions_scanned': len(nodes), 'source_sha256': source_digest.hexdigest(),
              'entrypoint': 'xstart', 'directly_reachable_functions': len(reached),
              'directly_reachable_imports': len(paths), 'current_stop_wrapper': current,
              'current_stop_callers': sorted(parents[current]),
              'ancestors': [{'function': name, 'distance': distance,
                             'imports_in_source_order': nodes[name]['imports_in_source_order']}
                            for name, distance in sorted(ancestors.items(), key=lambda pair: (pair[1], pair[0]))],
              'user_profile_ui_content_candidates': users,
              'all_import_paths': paths,
              'nearby_imports': {name: callers for name, callers in sorted(nearby_imports.items())},
              'indirect_call_sites_not_resolved': sum(node['indirect_call_sites'] for node in nodes.values()),
              'complete_boot_checklist': False,
              'limitations': ['Direct calls only; indirect/vtable targets need separate analysis or device traces',
                              'Conditional branches and later gameplay can be included; paths do not prove execution order']}
    (ROOT / 'reports/boot-service-map.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    def family(name):
        if name.startswith(('NetDll_', 'XNet', 'XamSession')): return 'Rede e sessoes'
        if name.startswith(('XAudio', 'XMA')): return 'Audio'
        if name.startswith(('Vd', 'D3D', 'XVideo', 'XGetVideo')): return 'Video e GPU'
        if name.startswith('XamUser'): return 'Usuario e perfil'
        if name.startswith('XamShow'): return 'Telas do sistema'
        if name.startswith(('XamContent', 'XamEnumerate', 'XamCreateEnumerator')): return 'Conteudo e armazenamento'
        if name.startswith(('XamInput', 'XamResetInactivity', 'XamEnableInactivity')): return 'Controles'
        if 'File' in name or 'Directory' in name or name.startswith('Fsc'): return 'Arquivos'
        return 'Kernel, memoria e outros'
    groups = defaultdict(list)
    for name in imports: groups[family(name)].append(name)
    lines = ['# Checklist de servicos do UFC3', '',
             'Mapa extraido das chamadas diretas dos fontes originais recompilados. Ligado significa que o runtime',
             'tem um provedor selecionado; nao significa que todo o recurso ou o boot foi validado no Switch.', '',
             '| Grupo | Imports do jogo | Ligados | Pendentes |', '|---|---:|---:|---:|']
    for group, names in sorted(groups.items()):
        bound = sum(name in selected for name in names)
        lines.append(f'| {group} | {len(names)} | {bound} | {len(names)-bound} |')
    lines += ['', '## Ordem de trabalho antecipada', '',
              '1. Sincronizacao: 0.47 passou nos 73 testes; 0.48 liga TryEnter ao grupo real de secoes criticas e testa falha imediata, recursao e transferencia entre threads.',
              '2. Usuario e perfil local: nove consultas integradas; identidade, gravacao, leitura e evento passaram na 0.41.',
              '3. Telas de selecao, enumeradores e armazenamento de conteudo ainda precisam de integracao.',
              '4. Grafica: 0.47 consumiu ME_INIT do titulo. 0.48 acrescenta quatro shaders inline reais do XEX e teste de VS/PS pelo ring; PS81 complexo e frame do UFC ainda pendentes.',
              '5. Demais chamadas de rede: inicializacao local ja testada na 0.39; Xbox Live e System Link indisponiveis.',
              '6. Confirmar no aparelho os caminhos efetivamente executados e atualizar o mapa com novos alvos indiretos.', '',
              '## Chamadas de usuario, perfil, telas e conteudo', '',
              '| Consulta | Estado | Chamadores diretos | Perto do caminho atual |', '|---|---|---:|---|']
    for row in users:
        status = 'Ligada' if row['bound'] else 'Pendente (stub no SDK)' if row['sdk_stub_only'] else 'Pendente'
        lines.append(f"| {row['name']} | {status} | {len(row['direct_callers'])} | {'Sim' if row['near_current_path'] else 'Nao demonstrado'} |")
    lines += ['', '## Limites da previsao', '',
              f"Foram examinadas {len(nodes):,} funcoes originais. A travessia direta de xstart alcanca apenas {len(reached)} funcoes e {len(paths)} imports: o jogo passa a execucao para callbacks, threads e tabelas virtuais.",
              f"Ha {report['indirect_call_sites_not_resolved']:,} pontos de chamada indireta nao resolvidos por este passe.",
              'O grupo proximo usa ate tres niveis de chamadores da consulta atual e ate quatro niveis de chamadas seguintes.',
              'Pode incluir ramos de erro, funcoes online e partes posteriores do jogo. Portanto, esta lista antecipa grupos, mas nao e uma sequencia garantida de boot.',
              'O mapa detalhado, os chamadores e os caminhos diretos estao em reports/boot-service-map.json.', '']
    (ROOT / 'BOOT_CHECKLIST.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('functions_scanned', 'directly_reachable_functions',
                                                  'directly_reachable_imports', 'current_stop_callers', 'ancestors')}, indent=2))


if __name__ == '__main__':
    main()
