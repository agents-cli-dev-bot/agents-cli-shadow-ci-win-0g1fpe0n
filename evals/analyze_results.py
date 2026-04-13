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

    explicit_pass_rate = (len(explicit_passes) / len(explicit_runs)) * 100 if explicit_runs else 0
    implicit_pass_rate = (len(implicit_passes) / len(implicit_runs)) * 100 if implicit_runs else 0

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
        'explicit_pass_rate': f"{explicit_pass_rate:.1f}%",
        'implicit_pass_rate': f"{implicit_pass_rate:.1f}%",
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

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('summary', nargs='?', default='results_summary.json')
    parser.add_argument('metadata', nargs='?', default='run_metadata.json')
    parser.add_argument('--registry', action='store_true', help='Update benchmark_history.jsonl')
    args = parser.parse_args()

    res = analyze(args.summary, args.metadata)
    if res:
        if args.registry:
            update_registry(res)
        else:
            print(json.dumps(res, indent=2))
