"""CLI campaign commands: identical application service to HTTP API."""
import argparse
from pathlib import Path

from .configuration import CampaignDraftRequest
from .service import CampaignService, SkillLaunch
from .store import QueueRequest


def register(commands):
    campaign = commands.add_parser('campaign', help='Synthetic campaign drafts and runs')
    sub = campaign.add_subparsers(dest='campaign_command', required=True)
    for name in ('preview', 'save', 'launch-skill'):
        command = sub.add_parser(name)
        command.add_argument('config', type=Path)
        if name == 'launch-skill':
            command.add_argument('--request-id', required=True)
            command.add_argument('--confirm', action='store_true')
            command.add_argument('--expected-knowledge-id')
    edit = sub.add_parser('edit')
    edit.add_argument('draft_id')
    edit.add_argument('config', type=Path)
    edit.add_argument('--revision', type=int, required=True)
    launch = sub.add_parser('launch')
    launch.add_argument('draft_id')
    launch.add_argument('--revision', type=int, required=True)
    launch.add_argument('--request-id', required=True)
    launch.add_argument('--confirm', action='store_true')
    launch.add_argument('--expected-knowledge-id')
    for name in ('drafts', 'runs'):
        command = sub.add_parser(name)
        command.add_argument('--limit', type=int, default=20)
        command.add_argument('--offset', type=int, default=0)
    sub.add_parser('draft').add_argument('draft_id')
    for name in ('status', 'cancel', 'events'):
        command = sub.add_parser(name)
        command.add_argument('run_id')
        if name == 'events':
            command.add_argument('--after', type=int, default=0)
            command.add_argument('--limit', type=int, default=200)
        if name == 'cancel':
            command.add_argument('--confirm', action='store_true')


def read_request(path: Path) -> CampaignDraftRequest:
    with path.open('rb') as file:
        raw = file.read(16385)
    if len(raw) > 16384:
        raise ValueError('Campaign configuration exceeds 16 KiB.')
    return CampaignDraftRequest.model_validate_json(raw)


def run(args: argparse.Namespace, service: CampaignService) -> int:
    command = args.campaign_command
    if command in ('preview', 'save', 'edit', 'launch-skill'):
        body = read_request(args.config)
        if command == 'preview':
            result = service.preview(body)
        elif command == 'save':
            result = service.store.create_draft(body)
        elif command == 'edit':
            result = service.store.edit_draft(args.draft_id, args.revision, body)
        else:
            result = service.launch_skill(SkillLaunch(
                request=body, request_id=args.request_id, confirmed=args.confirm,
                expected_knowledge_id=args.expected_knowledge_id))
    elif command == 'launch':
        result = service.launch(args.draft_id, QueueRequest(
            request_id=args.request_id, draft_revision=args.revision, confirmed=args.confirm,
            expected_knowledge_id=args.expected_knowledge_id))
    elif command == 'drafts':
        result = service.list_drafts(args.limit, args.offset)
    elif command == 'draft':
        result = service.store.get_draft(args.draft_id)
    elif command == 'runs':
        result = service.list_runs(args.limit, args.offset)
    elif command == 'status':
        result = service.detail(args.run_id)
    elif command == 'events':
        result = service.events(args.run_id, args.after, args.limit)
    elif command == 'cancel':
        if not args.confirm:
            raise ValueError('Explicit cancellation confirmation required.')
        result = service.cancel(args.run_id)
    else:
        raise ValueError('Unsupported campaign command.')
    print(result.model_dump_json())
    return 1 if command == 'preview' and not result.valid else 0
