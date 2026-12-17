"""Export local API input diagnostics without starting a recording or touching a device."""
import argparse
import json
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request


def collect(base_url, output, *, opener=urllib.request.urlopen):
    url = urllib.parse.urlsplit(base_url)
    if url.scheme not in ('http', 'https') or not url.netloc or url.query or url.fragment:
        raise ValueError('Specify the backend base URL, for example http://127.0.0.1:8011')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    report = {'scope': 'input_troubleshooting_only', 'base_url': base_url.rstrip('/'),
        'diagnostic_discovery_requested': True, 'requests': {}}
    for key, path in [('status', '/status'), ('discovered_streams', '/lsl/streams?include_diagnostics=true')]:
        address = report['base_url'] + '/api/sleep-protocol' + path
        try:
            with opener(address, timeout=8) as response:
                body = response.read(2_000_001)
                if len(body) > 2_000_000:
                    raise ValueError('API response exceeds the diagnostic size limit')
                value = json.loads(body)
            if not isinstance(value, dict if key == 'status' else list):
                raise ValueError('Unexpected API JSON response type')
            report[key] = value
            report['requests'][key] = {'ok': True}
        except (OSError, ValueError) as exc:
            report['requests'][key] = {'ok': False, 'type': type(exc).__name__, 'message': str(exc)}
    report['export_complete'] = all(item['ok'] for item in report['requests'].values())
    (output / 'input-report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf8')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description='Export input status and LSL discovery; keep the existing backend running')
    parser.add_argument('--base-url', default='http://127.0.0.1:8011')
    parser.add_argument('--output', required=True, type=Path, help='New output directory')
    args = parser.parse_args(argv)
    try:
        report = collect(args.base_url, args.output)
    except (OSError, ValueError) as exc:
        print(f'Export failed: {type(exc).__name__}: {exc}')
        return 1
    print('Saved:', args.output / 'input-report.json')
    status = report.get('status', {})
    print(json.dumps({'export_complete': report['export_complete'], 'running': status.get('running'),
        'end_reason': status.get('end_reason'), 'adapter_error': status.get('adapter_error'),
        'runtime_error': status.get('runtime_error'), 'stream_health': status.get('stream_health'),
        'requests': report['requests']}, ensure_ascii=False, indent=2))
    print('Export only; this does not verify physical units, ADC timing or physiological quality.')
    return 0 if report['export_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
