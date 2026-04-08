#!/usr/bin/env python3
import os
from azure.servicebus import ServiceBusClient

conn = os.environ.get("SERVICEBUS_CONNECTION_STRING")
topic = os.environ.get("SERVICEBUS_TOPIC")
sub = os.environ.get("SERVICEBUS_SUBSCRIPTION")

client = ServiceBusClient.from_connection_string(conn)

with client:
    receiver = client.get_subscription_receiver(topic_name=topic, subscription_name=sub)
    with receiver:
        for msg in receiver:
            print("Event received:", str(msg))
            receiver.complete_message(msg)
