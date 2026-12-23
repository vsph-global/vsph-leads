"""CLI registration seam; no secrets accepted through command-line arguments."""
import argparse
import getpass
from pathlib import Path
import sys
import warnings

from .adapters import CLOUD_PROVIDERS, ENDPOINT, ProviderFailure
from .service import SettingsService, service_for


def register(commands):
    providers = commands.add_parser('providers', help='Configure a BYOK model provider or local Ollama')
    actions = providers.add_subparsers(dest='provider_action', required=True)
    actions.add_parser('status')
    configure = actions.add_parser('configure')
    configure.add_argument('provider', choices=(*CLOUD_PROVIDERS, 'ollama'))
    configure.add_argument('--credential-source', choices=('store', 'environment'))
    configure.add_argument('--endpoint')
    configure.add_argument('--tool-mode', choices=('native','json'), default='native')
    actions.add_parser('set-credential')
    for name in ('clear', 'remove-credential', 'discover', 'preflight'):
        action = actions.add_parser(name)
        action.add_argument('--confirm', action='store_true')
    select = actions.add_parser('select-model')
    select.add_argument('model_id')


def run(args: argparse.Namespace, service: SettingsService) -> int:
    try:
        action = args.provider_action
        if action == 'status':
            result = service.status()
        elif action == 'configure':
            endpoint = args.endpoint if args.endpoint is not None else ENDPOINT if args.provider == 'ollama' else None
            result = service.configure(args.provider, credential_source=args.credential_source, endpoint=endpoint, tool_mode=args.tool_mode)
        elif action == 'set-credential':
            with warnings.catch_warnings():
                warnings.simplefilter('error', getpass.GetPassWarning)
                secret = getpass.getpass('Provider API key (hidden): ')
            result = service.set_credential(secret)
        elif action == 'select-model':
            result = service.select_model(args.model_id)
        else:
            if not args.confirm:
                raise ProviderFailure('execution_denied')
            if action == 'remove-credential':
                result = service.remove_credential()
            elif action == 'clear':
                result = service.clear()
            elif action == 'discover':
                result = service.discover(True)
            elif action == 'preflight':
                result = service.preflight(True)
            else:
                raise ProviderFailure('request_rejected')
        print(result.model_dump_json())
        return 3 if result.error_code else 0
    except ProviderFailure as exc:
        print('Provider settings: ' + exc.code, file=sys.stderr)
        return 3
    except (getpass.GetPassWarning, EOFError, KeyboardInterrupt, OSError):
        print('Provider settings operation unavailable or cancelled', file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    # Feature-local verification entry point; the production CLI registers this same parser.
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', type=Path, required=True)
    register(parser.add_subparsers(dest='command', required=True))
    args = parser.parse_args(argv)
    return run(args, service_for(args.db))


if __name__ == '__main__':
    raise SystemExit(main())
