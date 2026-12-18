from app.infrastructure.event_bus.in_memory import InMemoryEventBus


class SampleEvent:
    pass


def test_event_bus_dispatches_to_subscriber():
    bus = InMemoryEventBus()
    received = []
    bus.subscribe(SampleEvent, received.append)
    event = SampleEvent()
    bus.publish(event)
    assert received == [event]


def test_event_bus_does_not_stop_other_handlers_if_one_fails():
    bus = InMemoryEventBus()
    received = []

    def broken_handler(event):
        raise RuntimeError("simulated handler failure")

    bus.subscribe(SampleEvent, broken_handler)
    bus.subscribe(SampleEvent, received.append)
    event = SampleEvent()
    bus.publish(event)
    assert received == [event]
