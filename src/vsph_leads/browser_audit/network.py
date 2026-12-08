"""Deny network transport for fixed in-memory fixtures (not an OS firewall)."""


def install_network_guards(context, denied: list[str], max_requests: int) -> None:
    def record(kind: str):
        if len(denied) <= max_requests:
            denied.append(kind)

    def deny_http(route):
        record(route.request.resource_type)
        route.abort()

    def isolate_socket(_socket):
        record('websocket')
        # Playwright mocks the socket unless connect_to_server() is called.
        # Never connect or forward messages. Synchronous close() inside the
        # routing callback can deadlock Playwright 1.57; context teardown closes
        # the isolated client. Fixture CSP separately blocks WebSocket creation.

    context.route('**/*', deny_http)
    context.route_web_socket('**/*', isolate_socket)
