from runtime.changes import changes
import argparse
import os
import sys
from domain import NAME, ACTIONS, TABLES
from runtime.codec import encode, decode
from runtime.commands import query, run
from runtime.maintenance import serve_job, status, cycle
from runtime.scenario import seed, demonstrate
from runtime.server import make_server
from runtime.storage import initialize
from runtime.validation import Problem


def parser():
    root = argparse.ArgumentParser(description=NAME)
    root.add_argument('--db', default=os.getenv('SERVICE_DB', 'data/service.db'))
    sub = root.add_subparsers(dest='mode', required=True)
    sub.add_parser('demo', help='在临时库依次演示正常请求与退化分支')
    sub.add_parser('seed', help='仅在空库载入示例')
    sub.add_parser('status', help='查询投影水位和后台任务心跳')
    serve = sub.add_parser('serve', help='启动 HTTP 服务')
    serve.add_argument('--host', default='127.0.0.1')
    serve.add_argument('--port', type=int, default=8000)
    serve.add_argument('--upstream')
    feed = sub.add_parser('changes', help='读取带序号的字段变动')
    feed.add_argument('--after', type=int, default=0)
    feed.add_argument('--entity', choices=TABLES.keys())
    job = sub.add_parser('job', help='执行或持续运行后台任务')
    job.add_argument('task', choices=['audit', 'project', 'snapshot'])
    job.add_argument('--repeat', action='store_true')
    view = sub.add_parser('records', help='读取业务记录或历史')
    view.add_argument('entity', choices=TABLES.keys())
    view.add_argument('--id')
    view.add_argument('--history', action='store_true')
    view.add_argument('--where', type=decode)
    view.add_argument('--after', type=int, default=0)
    view.add_argument('--limit', type=int, default=50)
    for name, module in ACTIONS.items():
        cmd = sub.add_parser(name, help=module.TITLE, description=encode(module.INPUTS))
        cmd.add_argument('body', help='JSON 对象，传 - 从标准输入读取')
        cmd.add_argument('--request-id')
        cmd.add_argument('--expected', type=int)
    return root


def main(args):
    path = args.db
    if args.mode == 'demo':
        return demonstrate()
    if args.mode == 'serve' and args.upstream:
        with make_server(None, args.host, args.port, args.upstream) as http:
            http.serve_forever()
        return None
    initialize(path)
    if args.mode == 'serve':
        with make_server(path, args.host, args.port) as http:
            http.serve_forever()
    elif args.mode == 'seed':
        return seed(path)
    elif args.mode == 'status':
        return status(path)
    elif args.mode == 'changes':
        return changes(path, args.after, entity=args.entity)
    elif args.mode == 'job':
        if args.repeat:
            serve_job(path, args.task)
        return cycle(path, args.task)
    elif args.mode == 'records':
        return query(path, args.entity, args.id, args.history, args.after, args.limit, args.where)
    else:
        body = decode(sys.stdin.read() if args.body == '-' else args.body)
        return run(path, args.mode, body, token=args.request_id, expected=args.expected)


if __name__ == '__main__':
    try:
        output = main(parser().parse_args())
        if isinstance(output, list):
            for item in output:
                print(encode(item))
        else:
            print(encode(output))
    except Problem as error:
        print(encode(error.details()), file=sys.stderr)
        sys.exit(2)
