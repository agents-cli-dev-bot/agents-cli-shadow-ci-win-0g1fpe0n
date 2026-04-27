# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
import json
import os
import sys

def analyze(summary_path='results_summary.json', metadata_path='run_metadata.json'):
    if not os.path.exists(summary_path) or not os.path.exists(metadata_path):
        print(f"Error: Required files ({summary_path}, {metadata_path}) not found.")
        return

    with open(summary_path, 'r') as f:
        data = json.load(f)

    with open(metadata_path, 'r') as f:
        metadata = json.load(f)

    total_runs = len(data)
    passes = [d for d in data if d['status'] == 'pass']
    pass_rate = (len(passes) / total_runs) * 100 if total_runs > 0 else 0

    explicit_runs = [d for d in data if d['id'].endswith('-EXP') or d['id'].endswith('-E')]
    implicit_runs = [d for d in data if not (d['id'].endswith('-EXP') or d['id'].endswith('-E'))]

    explicit_passes = [d for d in explicit_runs if d['status'] == 'pass']
    implicit_passes = [d for d in implicit_runs if d['status'] == 'pass']

    explicit_pass_rate = f"{(len(explicit_passes) / len(explicit_runs)) * 100:.1f}%" if explicit_runs else "N/A"
    implicit_pass_rate = f"{(len(implicit_passes) / len(implicit_runs)) * 100:.1f}%" if implicit_runs else "N/A"

    # Consistency
    case_ids = set(d['id'] for d in data)
    consistently_passing = 0
    consistently_failing = 0
    
    for cid in case_ids:
        case_runs = [d for d in data if d['id'] == cid]
        if all(d['status'] == 'pass' for d in case_runs):
            consistently_passing += 1
        elif all(d['status'] != 'pass' for d in case_runs):
            consistently_failing += 1

    # Per-generator
    generators = {}
    for d in data:
        gen = d['answer_generator']
        if gen not in generators:
            generators[gen] = {'total': 0, 'pass': 0, 'explicit_total': 0, 'explicit_pass': 0, 'implicit_total': 0, 'implicit_pass': 0}
        
        generators[gen]['total'] += 1
        if d['status'] == 'pass':
            generators[gen]['pass'] += 1
        
        is_explicit = d['id'].endswith('-EXP') or d['id'].endswith('-E')
        if is_explicit:
            generators[gen]['explicit_total'] += 1
            if d['status'] == 'pass':
                generators[gen]['explicit_pass'] += 1
        else:
            generators[gen]['implicit_total'] += 1
            if d['status'] == 'pass':
                generators[gen]['implicit_pass'] += 1

    # Command Recall and Effectiveness
    commands_stats = {} 
    
    for d in data:
        gen = d['answer_generator']
        is_explicit = d['id'].endswith('-EXP') or d['id'].endswith('-E')
        gen_type = 'Exp' if is_explicit else 'Imp'
        gen_name = 'Claude' if 'claude' in gen.lower() else 'Gemini'
        gen_key = f"{gen_name} ({gen_type})"
        
        obj_results = d.get('objective_results') or []
        for obj in obj_results:
            if obj['objective_type'] == 'cli_command':
                spec = obj.get('objective_spec', {})
                actual = obj.get('actual', {})
                
                required_cmds = [c['pattern'] for c in spec.get('commands', []) if c.get('required')]
                found_cmds = actual.get('commands_found', [])
                
                for cmd in required_cmds:
                    full_cmd = cmd.strip()
                    if full_cmd.startswith('agents-cli '):
                        tokens = full_cmd[len('agents-cli '):].split(' ')
                    else:
                        tokens = full_cmd.split(' ')
                    
                    # Remove flags
                    tokens = [t for t in tokens if not t.startswith('-')]
                    
                    if not tokens:
                        continue
                        
                    # Handle known groups
                    if tokens[0] in ('scaffold', 'eval', 'infra', 'data'):
                        if len(tokens) > 1:
                            base_cmd = f"{tokens[0]} {tokens[1]}"
                        else:
                            base_cmd = tokens[0]
                    else:
                        base_cmd = tokens[0]

                    # Normalize common renames
                    if base_cmd in ("init", "create"): 
                        base_cmd = "scaffold create"
                    elif base_cmd == "enhance": 
                        base_cmd = "scaffold enhance"
                    elif base_cmd == "upgrade": 
                        base_cmd = "scaffold upgrade"
                    elif base_cmd == "eval": 
                        base_cmd = "eval run"

                    if base_cmd not in commands_stats:
                        commands_stats[base_cmd] = {}
                    if gen_key not in commands_stats[base_cmd]:
                        commands_stats[base_cmd][gen_key] = {'required': 0, 'executed': 0, 'judge_pass': 0}
                    
                    commands_stats[base_cmd][gen_key]['required'] += 1
                    # Match against original found command
                    if any(cmd in f for f in found_cmds):
                        commands_stats[base_cmd][gen_key]['executed'] += 1
                        if d['status'] == 'pass':
                             commands_stats[base_cmd][gen_key]['judge_pass'] += 1

    results = {
        'total_runs': total_runs,
        'pass_rate': f"{pass_rate:.1f}%",
        'explicit_pass_rate': explicit_pass_rate,
        'implicit_pass_rate': implicit_pass_rate,
        'consistently_passing': consistently_passing,
        'consistently_failing': consistently_failing,
        'generators': generators,
        'commands_stats': commands_stats,
        'run_id': metadata.get('run_name', 'unknown'),
        'date': metadata.get('timestamp', '').split('T')[0],
        'case_set': metadata.get('case_set', 'unknown'),
        'generator_set': metadata.get('generator_set', 'unknown'),
    }
    return results

def update_registry(results, registry_path='evals/benchmark_history.jsonl'):
    entry = {
        'run_id': results['run_id'],
        'date': results['date'],
        'baseline_run_id': None, # Manual link preferred for now
        'case_set': results['case_set'],
        'generator_set': results['generator_set'],
        'overall_pass_rate': results['pass_rate'],
        'explicit_pass_rate': results['explicit_pass_rate'],
        'implicit_pass_rate': results['implicit_pass_rate'],
        'consistently_passing_count': results['consistently_passing'],
        'consistently_failing_count': results['consistently_failing'],
    }
    with open(registry_path, 'a') as f:
        f.write(json.dumps(entry) + '\n')
    print(f"Updated registry: {registry_path}")

def generate_markdown(results, registry_path='evals/benchmark_history.jsonl', template_path='evals/templates/benchmark_report.md'):
    if not os.path.exists(template_path):
        return f"Error: Template {template_path} not found."

    with open(template_path, 'r') as f:
        template = f.read()

    # Strip YAML frontmatter
    if template.startswith('---'):
        parts = template.split('---', 2)
        if len(parts) > 2:
            template = parts[2].strip()

    history = []
    if os.path.exists(registry_path):
        with open(registry_path, 'r') as f:
            for line in f:
                history.append(json.loads(line))
    
    baseline = None
    for entry in reversed(history):
        if entry['case_set'] == results['case_set'] and entry['run_id'] != results['run_id']:
            baseline = entry
            break

    def get_trend_arrow(current, prev):
        try:
            c = float(current.strip('%'))
            p = float(prev.strip('%'))
            if c > p: return "⬆️"
            if c < p: return "🔻"
            return "➡️"
        except: return "➡️"

    # Command status tables
    rows1 = []
    rows2 = []
    all_cmds = sorted(results['commands_stats'].keys())
    for cmd in all_cmds:
        stats = results['commands_stats'][cmd]
        def fmt_recall(key):
            s = stats.get(key, {})
            if not s.get('required'): return "N/A"
            return f"{(s['executed']/s['required'])*100:.1f}%"
        def fmt_effect(key):
            s = stats.get(key, {})
            if not s.get('executed'): return "N/A"
            return f"{(s['judge_pass']/s['executed'])*100:.1f}%"
        rows1.append(f"| `{cmd}` | {fmt_recall('Claude (Imp)')} | {fmt_recall('Claude (Exp)')} | {fmt_recall('Gemini (Imp)')} | {fmt_recall('Gemini (Exp)')} | N/A |")
        rows2.append(f"| `{cmd}` | {fmt_effect('Claude (Imp)')} | {fmt_effect('Claude (Exp)')} | {fmt_effect('Gemini (Imp)')} | {fmt_effect('Gemini (Exp)')} | N/A |")

    # Per-generator formatting
    def fmt_gen(name_pattern):
        for gen, stats in results['generators'].items():
            if name_pattern.lower() in gen.lower():
                return f"{stats['pass']}/{stats['total']} ({ (stats['pass']/stats['total'])*100:.1f}%) | {stats['explicit_pass']}/{stats['explicit_total']} ({ (stats['explicit_pass']/stats['explicit_total'])*100:.1f}%) | {stats['implicit_pass']}/{stats['implicit_total']} ({ (stats['implicit_pass']/stats['implicit_total'])*100:.1f}%)"
        return "N/A | N/A | N/A"

    replacements = {
        "[[REPORT_DATE]]": results['date'],
        "[[RUN_ID]]": results['run_id'],
        "[[BASELINE_ID]]": baseline['run_id'] if baseline else "N/A",
        "[[CASE_SET]]": results['case_set'],
        "[[GENERATOR_SET]]": results['generator_set'],
        "[[OVERALL_PASS_RATE]]": results['pass_rate'],
        "[[EXPLICIT_PASS_RATE]]": results['explicit_pass_rate'],
        "[[IMPLICIT_PASS_RATE]]": results['implicit_pass_rate'],
        "[[CONSISTENTLY_PASSING_COUNT]]": str(results['consistently_passing']),
        "[[CONSISTENTLY_FAILING_COUNT]]": str(results['consistently_failing']),
        "[[BASELINE_PASS_RATE]]": baseline['overall_pass_rate'] if baseline else "N/A",
        "[[OVERALL_TREND_ICON]]": get_trend_arrow(results['pass_rate'], baseline['overall_pass_rate']) if baseline else "➡️",
        "[[TOTAL_EVALUATIONS]]": str(results['total_runs']),
        "[[BASELINE_EXPLICIT_RATE]]": baseline['explicit_pass_rate'] if baseline else "N/A",
        "[[EXPLICIT_TREND_ICON]]": get_trend_arrow(results['explicit_pass_rate'], baseline['explicit_pass_rate']) if baseline else "➡️",
        "[[BASELINE_IMPLICIT_RATE]]": baseline['implicit_pass_rate'] if baseline else "N/A",
        "[[IMPLICIT_TREND_ICON]]": get_trend_arrow(results['implicit_pass_rate'], baseline['implicit_pass_rate']) if baseline else "➡️",
        "[[BASELINE_CONSISTENTLY_PASSING_COUNT]]": str(baseline['consistently_passing_count']) if baseline else "N/A",
        "[[BASELINE_CONSISTENTLY_FAILING_COUNT]]": str(baseline['consistently_failing_count']) if baseline else "N/A",
        "[[EXECUTIVE_SUMMARY]]": f"Automated data summary for run `{results['run_id']}`.",
        "[[GEN_CLAUDE_OVERALL]]": fmt_gen('claude').split('|')[0].strip(),
        "[[GEN_CLAUDE_EXPLICIT]]": fmt_gen('claude').split('|')[1].strip(),
        "[[GEN_CLAUDE_IMPLICIT]]": fmt_gen('claude').split('|')[2].strip(),
        "[[GEN_GEMINI_OVERALL]]": fmt_gen('gemini').split('|')[0].strip(),
        "[[GEN_GEMINI_EXPLICIT]]": fmt_gen('gemini').split('|')[1].strip(),
        "[[GEN_GEMINI_IMPLICIT]]": fmt_gen('gemini').split('|')[2].strip(),
        "[[COMMAND_TABLE_1]]": "\n".join(rows1),
        "[[COMMAND_TABLE_2]]": "\n".join(rows2),
    }

    for key, val in replacements.items():
        template = template.replace(key, val)

    return template

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('summary', nargs='?', default='results_summary.json')
    parser.add_argument('metadata', nargs='?', default='run_metadata.json')
    parser.add_argument('--registry', action='store_true', help='Update benchmark_history.jsonl')
    parser.add_argument('--markdown', action='store_true', help='Output filled-in markdown report')
    args = parser.parse_args()

    res = analyze(args.summary, args.metadata)
    if res:
        if args.registry:
            update_registry(res)
        if args.markdown:
            print(generate_markdown(res))
        if not args.registry and not args.markdown:
            print(json.dumps(res, indent=2))
