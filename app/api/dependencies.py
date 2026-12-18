from fastapi import Request


def get_adapters(request: Request):
    return request.app.state.biller_adapters


def get_event_bus(request: Request):
    return request.app.state.event_bus
