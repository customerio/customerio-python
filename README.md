<p align=center>
  <a href="https://customer.io">
    <img src="https://avatars.githubusercontent.com/u/1152079?s=200&v=4" height="60">
  </a>
</p>

[![Gitpod Ready-to-Code](https://img.shields.io/badge/Gitpod-Ready--to--Code-blueviolet?logo=gitpod)](https://gitpod.io/#https://github.com/customerio/customerio-python/)
![PyPI](https://img.shields.io/pypi/v/customerio)
![Software License](https://img.shields.io/github/license/customerio/customerio-python)
[![Build status](https://github.com/customerio/customerio-python/actions/workflows/main.yml/badge.svg)](https://github.com/customerio/customerio-python/actions/workflows/main.yml)
![PyPI - Python Version](https://img.shields.io/pypi/pyversions/customerio)
![PyPI - Downloads](https://img.shields.io/pypi/dm/customerio)

# Customer.io Python

This module is tested with Python 3.10 through 3.14. If you send data only to Customer.io, use this library's Track API calls, as [About Customer.io's APIs](https://docs.customer.io/integrations/api/customerio-apis/) recommends. If you also send your data to other destinations, use the Pipelines API instead, through this library's [`PipelinesClient`](#send-data-to-the-pipelines-api) or our [Data Pipelines Python library](https://github.com/customerio/cdp-analytics-python).

## Installing

```bash
pip install customerio
```

## Usage

```python
from customerio import CustomerIO, Regions

cio = CustomerIO(site_id, api_key, region=Regions.US)
cio.identify(id="5", email="customer@example.com", name="Bob", plan="premium")
cio.track(customer_id="5", name="purchased")
cio.track(customer_id="5", name="purchased", data={"price": 23.45})
```

### Quick start

Create a client with your secret key (`sk_…`). It sends tracking calls to the Track API and transactional messages to the App API, and picks the US or EU region from the key.

```python
import os

from customerio import Client

cio = Client(api_key=os.environ["CIO_API_KEY"])
cio.identify(id="user_123", email="a@example.com")
cio.track(customer_id="user_123", name="order_completed")
cio.send_email(
    {
        "to": "a@example.com",
        "identifiers": {"id": "user_123"},
        "transactional_message_id": 5,
    }
)
```

Passing `Regions.US` or `Regions.EU` when it disagrees with the key's region raises an error. A custom `Region` is accepted. Legacy App API keys still work for transactional and other App API calls, and default to `Regions.US` unless you pass `region`. Tracking calls send the key as a Bearer token, so on Pipelines workspaces they need a new secret key (`sk_…`) tied to a source.

`identify`, `track`, `track_anonymous`, `pageview`, `report_metric` and the `send_*` methods are on the client directly. The rest of the Track and App API are on `cio.track_client` and `cio.api_client`.

If a call is refused, it raises a `KeyCapabilityError` (a subclass of `CustomerIOException`). A public key (`pk_…`) raises it before any request when you send a transactional message. A 401 or 403 from the server is re-raised as a `KeyCapabilityError` too, chained from the original error. A 401 or 403 can come from the key, its permissions, an IP allowlist or a disabled workspace.

```python
from customerio import KeyCapabilityError

try:
    cio.send_email(request)
except KeyCapabilityError as e:
    # e.capability == "transactional", e.status_code == 401
    print(e)  # The request to send transactional messages was refused (401): ...
```

### Instantiating customer.io object

Create an instance of the client with your [Customer.io credentials](https://fly.customer.io/settings/api_credentials).

```python
from customerio import CustomerIO, Regions

cio = CustomerIO(site_id, api_key, region=Regions.US)
```
`region` is optional and takes one of two values—`Regions.US` or `Regions.EU`. If you do not specify your region, we assume that your account is based in the US (`Regions.US`). If your account is based in the EU and you do not provide the correct region (`Regions.EU`), we'll route requests to our EU data centers accordingly, however this may cause data to be logged in the US. 

Each client (`CustomerIO`, `APIClient`, `Client` and `PipelinesClient`) has a `close()` method: call it when you are done to release the HTTP connection pool, or use the client in a `with` block, which closes it for you.

### Create or update a Customer.io customer profile

```python
cio.identify(id="5", email="customer@example.com", name="Bob", plan="premium")
```

Only the id field is used to identify the customer here.  Using an existing id with
a different email (or any other attribute) will update/overwrite any pre-existing
values for that field.

You can pass any keyword arguments to the `identify` method. These kwargs will be converted to custom attributes.

See original REST documentation [here](http://customer.io/docs/api/track/#operation/identify)

### Track a custom event

```python
cio.track(customer_id="5", name="purchased")
```

### Track a custom event with custom data values

```python
cio.track(customer_id="5", name="purchased", data={"price": 23.45, "product": "widget"})
```

Pass custom event attributes to `track` in the `data` dict.

See original REST documentation [here](http://customer.io/docs/api/track/#operation/track)

### Track a custom event with an event id or timestamp

```python
cio.track(
    customer_id="5",
    name="purchased",
    data={"price": 23.45, "product": "widget"},
    id="01HB4HBDKTFWYZCK01DMRSWRFD",
    timestamp=1561231234,
)
```

Pass `id` to provide a unique event identifier for deduplication. Pass `timestamp` to set the event time. These fields are sent as top-level event fields, not as custom attributes in `data`.

### Track a page view or screen view

```python
cio.track(customer_id="5", name="https://example.com/pricing", event_type="page")
cio.track(customer_id="5", name="home", event_type="screen")
```

Pass the keyword-only `event_type` to set the event's top-level `type`: `"page"` for a website page view, `"screen"` for a mobile app screen view, or `"event"`. For page and screen events, `name` is the page or screen the person viewed. Without `event_type`, the event gets the `event` type.

See original REST documentation [here](http://customer.io/docs/api/track/#operation/track)

### Backfill a custom event

```python
from datetime import datetime, timedelta

customer_id = "5"
event_type = "purchase"

# Backfill an event one hour in the past
event_date = datetime.utcnow() - timedelta(hours=1)
cio.backfill(customer_id, event_type, event_date, price=23.45, coupon=True)

event_timestamp = 1408482633
cio.backfill(customer_id, event_type, event_timestamp, price=34.56)

event_timestamp = "1408482680"
cio.backfill(customer_id, event_type, event_timestamp, price=45.67)
```

Event timestamp may be passed as a ```datetime.datetime``` object, an integer or a string UNIX timestamp

Keyword arguments to backfill are converted to custom event attributes.

See original REST documentation [here](http://customer.io/docs/api/track/#operation/track)

### Track an anonymous event

```python
cio.track_anonymous(
    anonymous_id="anon-event", name="purchased", data={"price": 23.45, "product": "widget"}
)
```

An anonymous event is an event associated with a person you haven't identified. The event requires an `anonymous_id` representing the unknown person and an event `name`. When you identify a person, you can set their `anonymous_id` attribute. If [event merging](https://customer.io/docs/anonymous-events/#turn-on-merging) is turned on in your workspace, and the attribute matches the `anonymous_id` in one or more events that were logged within the last 30 days, we associate those events with the person.

Like `track`, `track_anonymous` accepts custom event attributes in `data` and optional top-level `id`, `timestamp` and `event_type` fields:

```python
cio.track_anonymous(
    anonymous_id="anon-event", name="https://example.com/pricing", event_type="page"
)
```

#### Anonymous invite events

If you previously sent [invite events](https://customer.io/docs/journeys/anonymous-invite-emails/), you can achieve the same functionality by sending an anonymous event with the anonymous identifier set to `None`. To send anonymous invites, your event *must* include a `recipient` attribute. 

```python
cio.track_anonymous(
    anonymous_id=None,
    name="invite",
    data={"first_name": "alex", "recipient": "alex.person@example.com"},
)
```

### Delete a customer profile
```python
cio.delete(customer_id="5")
```

Deletes the customer profile for a specified customer.

This method returns nothing.  Attempts to delete non-existent customers will not raise any errors.

See original REST documentation [here](https://customer.io/docs/api/track/#operation/delete)


You can pass any keyword arguments to the `identify` method. These kwargs will be converted to custom attributes.

### Merge duplicate customer profiles

When you merge two people, you pick a primary person and merge a secondary, duplicate person into it. The primary person remains after the merge and the secondary is deleted. This process is permanent: you cannot recover the secondary person.

For each person, you'll set the type of identifier you want to use to identify a person—one of `id`, `email`, or `cio_id`—and then you'll provide the corresponding identifier.

```python
## Please import identifier types
cio.merge_customers(
    primary_id_type=ID,
    primary_id="cool.person@company.com",
    secondary_id_type=EMAIL,
    secondary_id="cperson@gmail.com",
)
```

### Add a device
```python
cio.add_device(customer_id="1", device_id="device_hash", platform="ios")
```

Adds the device `device_hash` with the platform `ios` for a specified customer.

Supported platforms are `ios` and `android`. 

Optionally, `last_used` can be passed in to specify the last touch of the device. Otherwise, this attribute is set by the API.

```python
cio.add_device(customer_id="1", device_id="device_hash", platform="ios", last_used=1514764800)
```

This method returns nothing.

### Delete a device
```python
cio.delete_device(customer_id="1", device_id="device_hash")
```

Deletes the specified device for a specified customer.

This method returns nothing. Attempts to delete non-existent devices will not raise any errors.

### Suppress a customer
```python
cio.suppress(customer_id="1")
```

Suppresses the specified customer. They will be deleted from Customer.io, and we will ignore all further attempts to identify or track activity for the suppressed customer ID

See REST documentation [here](https://customer.io/docs/api/track/#operation/suppress)

### Unsuppress a customer
```python
cio.unsuppress(customer_id="1")
```

Unsuppresses the specified customer. We will remove the supplied id from our suppression list and start accepting new identify and track calls for the customer as normal

See REST documentation [here](https://customer.io/docs/api/track/#operation/unsuppress)

### Find your account region
```python
region = cio.get_account_region()
print(region["region"], region["url"])
```

Returns `{"url": ..., "region": ..., "environment_id": ...}` for your Track API credentials: the Track API URL to use, `us` or `eu`, and the id of the workspace the credentials are for. Either region's Track API gives the same answer.

See REST documentation [here](https://customer.io/docs/api/track/#operation/getRegion)

### Submit a form
```python
cio.submit_form("newsletter-signup", {"email": "cool.person@example.com", "first_name": "Cool"})
```

Submits a form response. The form id is yours to choose; an id Customer.io doesn't recognize creates a new form connection on the Connections tab of the Integrations page. Field values must be strings, and the fields must hold one identifier, `id` or `email` (as your workspace allows); a person who doesn't exist yet is created.

See REST documentation [here](https://customer.io/docs/api/track/#operation/submitForm)

### Send a single v2 request
```python
cio.entity(
    {
        "type": "person",
        "action": "identify",
        "identifiers": {"id": "5"},
        "attributes": {"first_name": "Cool"},
    }
)
```

Sends one operation to the v2 entity endpoint, in the same form as one item of `cio.batch([...])`: `type` and `action` choose the operation and the other keys depend on them.

See REST documentation [here](https://customer.io/docs/api/track/#operation/entity)

With the one key `Client`, these calls are on `cio.track_client`.

### Report a delivery metric
```python
cio.report_metric({"delivery_id": delivery_id, "metric": "opened"})
cio.report_metric(
    {
        "delivery_id": delivery_id,
        "metric": "clicked",
        "href": "https://example.com/pricing",
        "timestamp": 1613063089,
    }
)
```

Reports what happened to a message you deliver or track outside Customer.io's own channels and SDKs. `delivery_id` is the message's `CIO-Delivery-ID` and is required, and so is `metric`, whose accepted values depend on the message's channel. `timestamp`, `recipient` (a string), `reason` and `href` are optional. The endpoint needs no authentication. With the one key `Client`, call `cio.report_metric(...)` directly.

See REST documentation [here](https://customer.io/docs/api/track/#operation/metrics)

### Unsubscribe a person from a delivery
```python
cio.unsubscribe(delivery_id)
cio.unsubscribe(delivery_id, False)  # subscribe them again
```

For a custom unsubscribe page: sets the `unsubscribed` attribute of the person the message went to and attributes the unsubscribe to that delivery. `unsubscribe=False` sets the attribute back to false. Custom subscription attributes are not changed; update them with `cio.identify(...)`. The request goes to the root of the Track API host and needs no authentication. With the one key `Client`, call it on `cio.track_client`.

See REST documentation [here](https://customer.io/docs/api/track/#operation/unsubscribe)

### Send Transactional Messages

To use the [Transactional API](https://customer.io/docs/journeys/transactional-api), instantiate the Customer.io object using an [app key](https://customer.io/docs/managing-credentials#app-api-keys) and create a request object for your message type.

## Email

SendEmailRequest requires:
* `transactional_message_id`: the ID of the transactional message you want to send, or the `body`, `_from`, and `subject` of a new message.
* `to`: the email address of your recipients 
* a `message_data` object containing properties that you want reference in your message using Liquid.
* You can also send attachments with your message. Use `attach` to encode attachments.

An `identifiers` object containing the `email` and/or `id` of your recipient is optional when `to` is a single address: leave it out and Customer.io uses that address as the person's `email` identifier. If the person you reference does not exist, Customer.io creates them.

Use `send_email` referencing your request to send a transactional message. [Learn more about transactional messages and `SendEmailRequest` properties](https://customer.io/docs/journeys/transactional-api).

```python
from customerio import APIClient, Regions, SendEmailRequest

client = APIClient("your API key", region=Regions.US)

request = SendEmailRequest(
    to="person@example.com",
    _from="override.sender@example.com",
    transactional_message_id="3",
    message_data={
        "name": "person",
        "items": [
            {
                "name": "shoes",
                "price": "59.99",
            },
        ],
    },
    identifiers={
        "email": "person@example.com",
    },
)

with open("receipt.pdf", "rb") as f:
    request.attach("receipt.pdf", f.read())

response = client.send_email(request)
print(response)
```

## Push

SendPushRequest requires:
* `transactional_message_id`: the ID of the transactional push message you want to send.
* an `identifiers` object containing the `id` or `email` of your recipient. If the profile does not exist, Customer.io will create it.

`send_push`, `send_sms`, `send_whatsapp`, `send_inbox_message` and `send_in_app` raise `CustomerIOException` before sending when either is missing, with the API's own message, like `Missing required field: "identifiers".`

Use `send_push` referencing your request to send a transactional message. [Learn more about transactional messages and `SendPushRequest` properties](https://customer.io/docs/journeys/transactional-api).

```python
from customerio import APIClient, Regions, SendPushRequest

client = APIClient("your API key", region=Regions.US)

request = SendPushRequest(
    transactional_message_id="3",
    message_data={
        "name": "person",
        "items": [
            {
                "name": "shoes",
                "price": "59.99",
            },
        ],
    },
    identifiers={
        "id": "2",
    },
)

response = client.send_push(request)
print(response)
```

## SMS

SendSMSRequest requires:
* `transactional_message_id`: the ID of the transactional SMS message you want to send.
* an `identifiers` object containing the `id` or `email` of your recipient. If the profile does not exist, Customer.io will create it.

`to` is the phone number in E.164 format.

Use `send_sms` referencing your request to send a transactional message. [Learn more about transactional messages and `SendSMSRequest` properties](https://customer.io/docs/journeys/transactional-api).

```python
from customerio import APIClient, Regions, SendSMSRequest

client = APIClient("your API key", region=Regions.US)

request = SendSMSRequest(
    transactional_message_id="3",
    to="+15551234567",
    message_data={
        "name": "person",
    },
    identifiers={
        "id": "2",
    },
)

response = client.send_sms(request)
print(response)
```

## In-app

SendInAppRequest requires:
* `transactional_message_id`: the ID of the transactional in-app message you want to send.
* an `identifiers` object containing the `id` or `email` of your recipient. If the profile does not exist, Customer.io will create it.

The message shows in your app, through the Customer.io SDK, on the devices of the person you identify. Your workspace needs in-app messaging enabled.

Use `send_in_app` referencing your request to send a transactional message. [Learn more about transactional messages and `SendInAppRequest` properties](https://customer.io/docs/journeys/transactional-api).

```python
from customerio import APIClient, Regions, SendInAppRequest

client = APIClient("your API key", region=Regions.US)

request = SendInAppRequest(
    transactional_message_id="3",
    message_data={
        "name": "person",
    },
    identifiers={
        "id": "2",
    },
)

response = client.send_in_app(request)
print(response)
```

## Inbox

SendInboxMessageRequest requires:
* `transactional_message_id`: the ID of the transactional inbox message you want to send.
* an `identifiers` object containing the `id` or `email` of your recipient. If the profile does not exist, Customer.io will create it.

Inbox messages deliver a JSON payload to your web app through the Customer.io JavaScript SDK, for a notification center or message feed.

Use `send_inbox_message` referencing your request to send a transactional message. [Learn more about transactional messages and `SendInboxMessageRequest` properties](https://customer.io/docs/journeys/transactional-api).

```python
from customerio import APIClient, Regions, SendInboxMessageRequest

client = APIClient("your API key", region=Regions.US)

request = SendInboxMessageRequest(
    transactional_message_id="3",
    message_data={
        "name": "person",
    },
    identifiers={
        "id": "2",
    },
)

response = client.send_inbox_message(request)
print(response)
```

## WhatsApp

SendWhatsAppRequest requires:
* `transactional_message_id`: the ID of the transactional WhatsApp message you want to send.
* an `identifiers` object containing the `id` or `email` of your recipient. If the profile does not exist, Customer.io will create it.

`to` is the WhatsApp number in E.164 format.

Use `send_whatsapp` referencing your request to send a transactional message. [Learn more about transactional messages and `SendWhatsAppRequest` properties](https://customer.io/docs/journeys/transactional-api).

```python
from customerio import APIClient, Regions, SendWhatsAppRequest

client = APIClient("your API key", region=Regions.US)

request = SendWhatsAppRequest(
    transactional_message_id="3",
    to="+15551234567",
    message_data={
        "name": "person",
    },
    identifiers={
        "id": "2",
    },
)

response = client.send_whatsapp(request)
print(response)
```

## Read and update transactional messages

You can look up your transactional messages, their content and their metrics using the `APIClient` with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Ids are the numeric ids of the message and of its content variants. A `language` is a code like `"fr"`; an empty string means the default language.

* `list_transactional_messages()`: every transactional message in the workspace, without its content.
* `get_transactional_message(transactional_id)`: one message's settings.
* `get_transactional_message_contents(transactional_id)`: the message's content variants, one per language.
* `get_transactional_message_content(transactional_id, content_id)`: one content variant.
* `get_transactional_message_language(transactional_id, language)`: the variant in one language.
* `get_transactional_message_deliveries(transactional_id, ...)`: the messages it sent. It takes `start` (the `next` cursor from the previous page), `limit`, `metric`, `start_ts`, `end_ts` and `get_tracked_responses`.
* `get_transactional_message_metrics(transactional_id, ...)`: delivery metrics over time. It takes `period` (`"hours"`, `"days"`, `"weeks"` or `"months"`) and `steps`.
* `get_transactional_message_link_metrics(transactional_id, ...)`: link clicks over time. It takes `period`, `steps` and `unique`, `True` to count each person's clicks once.

The filters are optional keyword arguments, left out of the request when `None`. Each call returns the API's JSON as a dict.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

message = client.list_transactional_messages()["messages"][0]
print(message["id"], message["name"])

page = client.get_transactional_message_deliveries(message["id"], limit=10, metric="delivered")
print(len(page["messages"]), page.get("next"))

metrics = client.get_transactional_message_metrics(message["id"], period="days", steps=7)
print(metrics["metric"]["series"])
```

To change a message's content, `update_transactional_message_content(transactional_id, content_id, content)` and `update_transactional_message_language(transactional_id, language, content)` take a dict of the fields to change, like `{"subject": "Your order shipped", "body": "..."}`. Only the fields you send change, and every later send uses the updated variant, so test it first.

With the one key `Client`, the same calls are on `cio.api_client`, for example `cio.api_client.list_transactional_messages()`.

## Read and update broadcasts

You can look up your API-triggered broadcasts, their actions and their metrics, and change their actions, using the `APIClient` with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Ids are the numeric ids of the broadcast and of its actions. A `language` is a code like `"fr"`; an empty string means the default language.

* `list_broadcasts()`: every API-triggered broadcast in the workspace.
* `get_broadcast(broadcast_id)`: one broadcast.
* `get_broadcast_triggers(broadcast_id, ...)`: the times the broadcast was triggered, newest first, 10 at a time. It takes `limit` and `start`, a trigger id: only older triggers are returned, so pass the last id of the previous page. Stop when a page is empty or its last id is 1: `start=1` reads as no `start` and returns the newest triggers again.
* `get_broadcast_actions(broadcast_id, ...)`: the broadcast's actions (messages and other steps), 10 at a time. It takes `start` (the `next` cursor from the previous page), `limit` and `sort` (`"asc"`, the default, or `"desc"`).
* `get_broadcast_action(broadcast_id, action_id)`: one action.
* `get_broadcast_action_language(broadcast_id, action_id, language)`: an action's translation in one language.
* `get_broadcast_messages(broadcast_id, ...)`: the messages the broadcast sent. It takes `start` (the `next` cursor from the previous page), `limit`, `metric`, `type` (a channel, like `"email"`), `start_ts`, `end_ts` and `get_tracked_responses`.
* `get_broadcast_metrics(broadcast_id, ...)`: delivery metrics over time. It takes `period` (`"hours"`, `"days"`, `"weeks"` or `"months"`), `steps` and `type`.
* `get_broadcast_metrics_links(broadcast_id, ...)`: link clicks over time. It takes `period`, `steps` and `unique`, `True` to count each person's clicks once.
* `get_broadcast_action_metrics(broadcast_id, action_id, ...)` and `get_broadcast_action_metrics_links(broadcast_id, action_id, ...)`: the same for one action. They take `period` and `steps`, and the link metrics also take `unique`; the channel comes from the action.

The filters are optional keyword arguments, left out of the request when `None`. Each call returns the API's JSON as a dict.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

broadcast = client.list_broadcasts()["broadcasts"][0]
print(broadcast["id"], broadcast["name"])

metrics = client.get_broadcast_metrics(broadcast["id"], period="days", steps=7)
print(metrics["metric"]["series"])

page = client.get_broadcast_messages(broadcast["id"], limit=10, type="email")
print(len(page["messages"]), page.get("next"))
```

To change an action, `update_broadcast_action(broadcast_id, action_id, content)` and `update_broadcast_action_language(broadcast_id, action_id, language, content)` take a dict of the fields to change and return the updated action, `{"action": {...}}`. Only the fields you send change, and the broadcast's next sends use the updated action, so test it first.

```python
action = client.update_broadcast_action(
    broadcast_id,
    action_id,
    {"subject": "Our spring sale starts today", "preheader_text": "Up to 30% off"},
)["action"]

client.update_broadcast_action_language(
    broadcast_id, action_id, "fr", {"subject": "Les soldes de printemps commencent"}
)
```

* A message action takes fields such as `subject`, `body`, `body_amp`, `preheader_text`, `recipient`, `from_id`, `reply_to_id` and `image_url`, a webhook action takes `url`, `method`, `headers` and `body`, and any action takes `sending_state` (`"automatic"`, `"draft"` or `"off"`).
* Content made with Design Studio, other than SMS, is updated through the Design Studio API instead.

With the one key `Client`, the same calls are on `cio.api_client`, for example `cio.api_client.list_broadcasts()`.

## Import data from a CSV

Use `create_import` to start an import from a CSV file at a public URL, and `get_import` to read its result. Both calls use an [app key](https://customer.io/docs/managing-credentials#app-api-keys).

This example starts a `device` import, which adds push tokens to people who already exist.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

response = client.create_import(
    {
        "name": "Device tokens",
        "type": "device",
        "identifier": "id",
        "data_file_url": "https://example.com/devices.csv",
    }
)
import_id = response["import"]["id"]

result = client.get_import(import_id)["import"]
print(result["state"])
print(result.get("error_download_url"))
```

`create_import` takes a dict and requires `data_file_url`, `type` and a non-empty `name`. The API also requires `identifier` (`id` or `email`) for a `device` import. The import runs in the background, so call `get_import` again until `state` shows it has finished.

A device file needs these columns:
* `id` or `email`, matching the `identifier` you chose
* `token`: the device's push token
* `platform`: `ios` or `android`
* `last_used` (optional): a unix timestamp in seconds

Any other column is saved as a device attribute.

Only people who already exist get devices. Rows for unknown people are skipped, and so are tokens repeated for another person. When rows were skipped, `error_download_url` can be set, even when the import succeeds.

`error_download_url` is an App API route. Request it with your app key as a Bearer token to get a link to the file. The response is JSON with a `url` field, a short-lived link to a CSV of the skipped rows and the reasons.

With the one key `Client`, the same calls are on `cio.api_client`, for example `cio.api_client.create_import(...)`.

## Look up customers

The `APIClient` reads people and their data with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Each call returns the API's JSON as a dict.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

people = client.get_customers_by_email("jane@example.com")["results"]

found = client.search_customers({"and": [{"segment": {"id": 4}}]}, limit=100)
for person in found["identifiers"]:
    print(person["cio_id"], person["id"], person["email"])

customer = client.get_customer_attributes("jane@example.com", id_type="email")["customer"]
profiles = client.get_customers_attributes(["1", "2"])["customers"]
```

* For one person: `get_customer_attributes`, `get_customer_activities`, `get_customer_messages`, `get_customer_relationships`, `get_customer_segments`, `get_customer_subscription_preferences` and `get_customer_optouts`.
* `id_type` says what kind of identifier you pass: `"id"`, `"email"`, `"phone"` or `"cio_id"`; without it, the value is read as an `id` (or a `cio_id`). `email` and `phone` work only when they are identifiers in your workspace. `get_customer_optouts` takes an `id` or `cio_id` only.
* Paged calls (`search_customers`, `get_customer_activities`, `get_customer_messages`, `get_customer_relationships`) return `next`; pass it back as `start` for the next page.
* `get_customers_attributes` takes up to 100 identifiers and leaves out people who don't exist.

To opt a person out of a sender, or back in, pass one entry per sender and channel to `update_customer_optouts`. `channel` is `"sms"` (the default) or `"whatsapp"`. It returns `None`, and the change shows up in `get_customer_optouts` a moment later.

```python
client.update_customer_optouts("1", [{"from": "+15551234567", "optout": True, "channel": "sms"}])
```

To list everyone in the workspace who has opted out of a sender, page through `list_optouts`. Each item is one person, with `customer_id`, `cio_id` and the `optouts` entries `get_customer_optouts` returns. It takes the keyword-only `from_` (one sender, sent as `from`), `start` (the `next` cursor from a previous page) and `limit` (up to 1000, default 100); `next` is absent or empty on the last page.

```python
start = None
while True:
    page = client.list_optouts(from_="+15551234567", start=start, limit=500)
    for person in page["optouts"]:
        print(person["cio_id"], person["optouts"])
    start = page.get("next")
    if not start:
        break
```

With the one key `Client`, the same calls are on `cio.api_client`.

## Look up and manage segments

The `APIClient` also reads segments by their numeric id. Each call returns the API's JSON as a dict.

```python
segments = client.list_segments()["segments"]

segment = client.get_segment(4)["segment"]
count = client.get_segment_customer_count(4)["count"]
used_by = client.get_segment_used_by(4)["used_by"]

page = client.get_segment_membership(4, limit=500)
while True:
    for person in page["identifiers"] or []:
        print(person["cio_id"], person["id"], person["email"])
    if not page["next"]:
        break
    page = client.get_segment_membership(4, start=page["next"], limit=500)
```

* `get_segment_membership` returns up to `limit` people per page (1000 by default, at most 30000) and a `next` cursor, empty on the last page.
* `get_segment_used_by` lists the ids of the automations (`campaigns`) and one-time sends (`sent_newsletters`, `draft_newsletters`) that use the segment.

Create and delete manual segments with the `APIClient`, and add or remove people with the Track client (`CustomerIO`, or `cio.track_client` on the one key `Client`):

```python
segment_id = client.create_segment("VIPs", description="Top buyers")["segment"]["id"]

cio.add_customers_to_segment(segment_id, ["1", "2"])
cio.remove_customers_from_segment(segment_id, ["jane@example.com"], id_type="email")

client.delete_segment(segment_id)
```

* `add_customers_to_segment` and `remove_customers_from_segment` take up to 1000 identifiers per call, all of the kind `id_type` names (`"id"` by default, `"email"`, `"cio_id"` or `"phone"`). The API doesn't check that the people exist and doesn't create profiles.
* Only manual segments can be created, changed or deleted this way. `delete_segment` returns `None`; the API refuses to delete a segment that something still uses (see `get_segment_used_by`).

## Export data

Use the `APIClient` with an [app key](https://customer.io/docs/managing-credentials#app-api-keys) to export people or deliveries to a CSV file. An export runs in the background: start it, poll `get_export` until its `status` is `"done"`, then ask `download_export` for a link to the file. Each call returns the API's JSON as a dict.

```python
import time

from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

export = client.create_customers_export(
    {"and": [{"segment": {"id": 3}}]}, attributes=["email", "plan"]
)["export"]

while export["status"] == "pending":
    time.sleep(10)
    export = client.get_export(export["id"])["export"]

if export["status"] == "done":
    print(client.download_export(export["id"])["url"])
```

* `create_customers_export(filters, attributes=None)` exports the people who match `filters`, built like the filter in `search_customers`. `attributes` adds columns.
* `create_deliveries_export(...)` exports messages. It takes keyword arguments only: one of `newsletter_id`, `campaign_id`, `action_id`, `template_id` or `transactional_message_id` to pick the source (with several, only the first of `action_id`, `campaign_id`, `template_id`, `newsletter_id`, `transactional_message_id` counts), and `start`, `end`, `attributes`, `metric` and `drafts`. Without `start` it covers the last 6 months, or all of a one-time send; ranges over 1 year are refused.
* `download_export` returns a link that expires after 15 minutes; it doesn't fetch the file.
* `list_exports()` returns the recent exports, newest first.

```python
response = client.create_deliveries_export(campaign_id=46, metric="delivered", start=1717200000)
export = response["export"]
```

With the one key `Client`, the same calls are on `cio.api_client`.

## Read objects

The `APIClient` also reads objects, such as companies or accounts, with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Each call returns the API's JSON as a dict. Object type ids are integers passed as strings; `list_object_types` gives you them.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

types = client.list_object_types()["types"]
type_id = types[0]["id"]

condition = {"field": "name", "operator": "exists", "type_id": type_id}
found = client.find_objects(type_id, {"object_attribute": condition}, limit=100)
for object_id in found["ids"]:
    attributes = client.get_object_attributes(type_id, object_id)["object"]["attributes"]

people = client.get_object_relationships(type_id, "acme")["cio_relationships"]
```

* `find_objects(object_type_id, filter)` takes `object_attribute` conditions combined with `and`, `or` and `not`; each condition needs a `type_id` matching `object_type_id`. It only reads, and returns `identifiers` (`object_id` and `cio_object_id`), `ids` and `next`.
* `id_type` on `get_object_attributes` and `get_object_relationships` says what kind of identifier you pass: `"object_id"` (the default) or `"cio_object_id"`.
* Paged calls (`find_objects`, `get_object_relationships`) return `next`, empty on the last page; pass it back as `start` for the next page. Pages hold 50 entries by default and up to 1000 with `limit`.

With the one key `Client`, the same calls are on `cio.api_client`.

## List activities

The `APIClient` also lists the activities across your workspace, like its activity log, with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). The call returns the API's JSON as a dict, newest activity first.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

page = client.list_activities(type="event", name="purchase", limit=100)
for activity in page["activities"]:
    print(activity["type"], activity["timestamp"])

more = client.list_activities(type="event", name="purchase", limit=100, start=page["next"])

mine = client.list_activities(customer_id="jane@example.com", id_type="email")
```

* Every filter is optional and passed by keyword: `start`, `limit`, `type`, `name`, `deleted`, `customer_id` and `id_type`.
* `name` (an event or attribute name) works only together with `type`.
* `deleted=True` adds the activities of people who were deleted.
* `customer_id` keeps one person's activities; `id_type` works as in [Look up customers](#look-up-customers).
* The call returns `next`; pass it back as `start` for the next page. Pages hold 10 activities by default and up to 100 with `limit`. Activity from the past 30 days is always there; older activity may not be.

With the one key `Client`, the same call is on `cio.api_client`.

## Read messages

The `APIClient` also reads the deliveries (individual messages) sent across your workspace, with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Each call returns the API's JSON as a dict.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

page = client.list_messages(campaign_id=23, metric="delivered", limit=100)
for message in page["messages"]:
    print(message["id"], message["type"], message["metrics"])

more = client.list_messages(campaign_id=23, metric="delivered", limit=100, start=page["next"])

message = client.get_message(page["messages"][0]["id"])["message"]
archived = client.get_archived_message(message["id"])["archived_message"]
```

* Every `list_messages` filter is optional and passed by keyword: `start`, `limit`, `type`, `metric`, `drafts`, `campaign_id`, `newsletter_id`, `action_id`, `start_ts`, `end_ts` and `get_tracked_responses`.
* Send at most one of `campaign_id`, `newsletter_id` and `action_id`.
* `drafts=True` returns drafts instead of sent messages.
* `start_ts` and `end_ts` are Unix timestamps. The API searches 6 months at most, the most recent 6 months by default.
* The call returns `next`; pass it back as `start` for the next page. Pages hold 50 messages by default and up to 1000 with `limit`.
* `get_tracked_responses=True` adds in-app survey responses, on `list_messages` and `get_message`.
* `get_archived_message` returns the copy of what was sent. The API allows 100 of these calls a day by default.

With the one key `Client`, the same calls are on `cio.api_client`.

## Manage snippets

Snippets are pieces of reusable content, like a common footer for your emails. The `APIClient` lists, creates, updates and deletes them with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Each call returns the API's JSON as a dict.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

for snippet in client.list_snippets()["snippets"]:
    print(snippet["name"], snippet["updated_at"])

client.create_snippet("footer", "<p>Thanks for reading, {{ customer.first_name }}</p>")
client.update_snippet("footer", "<p>Thanks for reading</p>")
client.delete_snippet("footer")
```

* A snippet's `name` is unique in the workspace, and its `value` is plain text or Liquid. Both are required strings; the API trims leading and trailing whitespace from them and refuses blank ones.
* `create_snippet(name, value)` returns `{"snippet": {...}}`. The API answers 422 when a snippet with that name already exists.
* `update_snippet(name, value)` creates the snippet with that name, or updates its value when it exists, and returns `{"snippet": {...}}`.
* `delete_snippet(name)` returns `None`. Only a snippet that is not in use can be deleted; the API answers 400 for one that is.

With the one key `Client`, the same calls are on `cio.api_client`.

## Manage reporting webhooks

Reporting webhooks post message and subscription events, like `email_sent` or `customer_unsubscribed`, to a URL of yours. The `APIClient` lists, gets, creates, updates and deletes them with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Each call returns the API's JSON as a dict.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

for webhook in client.list_reporting_webhooks()["reporting_webhooks"] or []:
    print(webhook["id"], webhook["name"], webhook["disabled"])

webhook = client.create_reporting_webhook(
    {
        "name": "Deliveries",
        "endpoint": "https://example.com/hook",
        "events": ["email_delivered", "email_bounced"],
    }
)
client.update_reporting_webhook(webhook["id"], {"disabled": True})
print(client.get_reporting_webhook(webhook["id"])["disabled"])
client.delete_reporting_webhook(webhook["id"])
```

* A webhook takes `endpoint` (the URL to post to; required), `events` (the event types to post), `name`, `disabled`, `full_resolution` (`True` posts every open and click, not only unique ones) and `with_content` (`True` adds the message content to `sent` events). The dict is sent as given.
* An enabled webhook needs at least one event, and starts posting events as soon as it is created; pass `"disabled": True` to create it without posting.
* `update_reporting_webhook(webhook_id, updates)` changes only the fields in `updates`, and a new `events` list replaces the old one.
* `list_reporting_webhooks()` has `None` for `reporting_webhooks` when there are none. `delete_reporting_webhook(webhook_id)` returns `None`.

With the one key `Client`, the same calls are on `cio.api_client`.

## Read and update campaigns

You can look up your campaigns (automations), their actions, metrics and messages, and change their actions, using the `APIClient` with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Ids are the numeric ids of the campaign and of its actions. A `language` is a code like `"fr"`; an empty string means the default language.

* `list_campaigns()`: every campaign in the workspace.
* `get_campaign(campaign_id)`: one campaign.
* `get_campaign_actions(campaign_id, ...)`: the campaign's actions (messages and other steps), 10 at a time. It takes `start` (the `next` cursor from the previous page), `limit` and `sort` (`"asc"`, the default, or `"desc"`).
* `get_campaign_action(campaign_id, action_id)`: one action.
* `get_campaign_action_language(campaign_id, action_id, language)`: an action's translation in one language.
* `get_campaign_messages(campaign_id, ...)`: the messages the campaign sent. It takes `start` (the `next` cursor from the previous page), `limit`, `type` (a channel, like `"email"`), `metric`, `drafts` (`True` for drafts instead of sent messages), `start_ts`, `end_ts` and `get_tracked_responses`.
* `get_campaign_metrics(campaign_id, ...)`: delivery metrics over time. Send `version="2"` with `start` and `end` (Unix timestamps), `res` (`"hours"`, `"days"`, `"weeks"` or `"months"`) and optionally `tz` (UTC by default); `type` limits the report to one channel. Without `version`, the API answers with its older version 1 window, in Eastern time.
* `get_campaign_action_metrics(campaign_id, action_id, ...)`: the same for one action, without `type`. For a message with translations, pass its `multi_language_branch_action_id` to get every language at once.
* `get_campaign_metrics_links(campaign_id, ...)` and `get_campaign_action_metrics_links(campaign_id, action_id, ...)`: link clicks over time. They take `period`, `steps` and `unique`, `True` to count each person's clicks once.
* `get_campaign_journey_metrics(campaign_id, start, end, resolution)`: how many journeys started in each `resolution` step (`"hours"`, `"days"`, `"weeks"` or `"months"`) and went on to reach each stage, like `messaged` or `converted`. `start` and `end` are Unix timestamps; all three are required.

Except for the journey metrics, the filters are optional keyword-only arguments, left out of the request when `None`. Each call returns the API's JSON as a dict.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

campaign = client.list_campaigns()["campaigns"][0]
print(campaign["id"], campaign["name"])

metrics = client.get_campaign_metrics(
    campaign["id"], version="2", start=1735718400, end=1736323200, res="days"
)
print(metrics["metric"]["series"])

journeys = client.get_campaign_journey_metrics(campaign["id"], 1735718400, 1736323200, "days")
print(journeys["journey_metric"]["converted"])

page = client.get_campaign_messages(campaign["id"], limit=10, type="email")
print(len(page["messages"]), page.get("next"))
```

To change an action, `update_campaign_action(campaign_id, action_id, content)` and `update_campaign_action_language(campaign_id, action_id, language, content)` take a dict of the fields to change and return the updated action, `{"action": {...}}`. Only the fields you send change, and the campaign's next sends use the updated action, so test it first. They take the same fields as the broadcast action updates above.

```python
action = client.update_campaign_action(
    campaign_id,
    action_id,
    {"subject": "Welcome aboard", "preheader_text": "Here's how to get started"},
)["action"]

client.update_campaign_action_language(
    campaign_id, action_id, "fr", {"subject": "Bienvenue parmi nous"}
)
```

With the one key `Client`, the same calls are on `cio.api_client`, for example `cio.api_client.list_campaigns()`.

## Trigger broadcasts

You can send an API-triggered broadcast, follow it, and cancel a scheduled one using the `APIClient` with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Ids are the numeric ids of the broadcast and of the trigger.

* `trigger_broadcast(broadcast_id, request=None)`: sends the broadcast and returns `{"id": ...}`, the trigger id. `request` is a `TriggerBroadcastRequest` or a dict with the same keys. Without one, or without an audience in it, the broadcast goes to the recipients saved on it.
* `get_broadcast_trigger_status(broadcast_id, trigger_id)`: the trigger and its progress, `{"trigger": {...}}`.
* `get_broadcast_trigger_errors(broadcast_id, trigger_id, ...)`: the problems found in the trigger's audience, like people who don't exist, as `{"errors": [...], "next": ...}`. It takes `start` (the `next` value from the previous page) and `limit`; stop when `next` is `0` or missing.
* `cancel_broadcast_trigger(broadcast_id, trigger_id)`: cancels a trigger scheduled with `scheduled_at` before it fires, and returns it with `cancelled_at` set. A trigger with a `rate_limit` can also be cancelled while it sends. The API answers 409 when the trigger is resolving its audience, sending without a `rate_limit`, or already sent. The broadcast itself isn't cancelled, so you can trigger it again.

`TriggerBroadcastRequest` takes keyword arguments, and only the ones you set are sent:

* The audience, at most one of: `recipients` (a filter of segment and attribute conditions, evaluated when the send fires), `ids`, `emails`, `phones` (matched to the `phone` attribute; include the country code), `per_user_data` (a list of dicts with an `id`, `email` or `phone` and that person's `data`) and `data_file_url` (a file with one such entry per line). Passing more than one raises `CustomerIOException`. The people must already exist in your workspace, and the lists take up to 10,000 people.
* `data`: values for the broadcast's Liquid, as `{{trigger.<key>}}`.
* `id_ignore_missing`, `email_ignore_missing`, `phone_ignore_missing`: `True` skips people who don't exist instead of failing the trigger. `email_add_duplicates`, `phone_add_duplicates`: `True` sends to every person who holds an address or number instead of failing the trigger. The phone flags also apply to the `phone` key in `per_user_data` and `data_file_url` entries.
* `scheduled_at`: a Unix timestamp in seconds to send at, instead of now. `expires_after`: seconds after the send starts past which unsent messages are discarded, up to 30 days. `rate_limit`: a dict like `{"rate": 1000, "period": "hour"}` that lets people in at that rate instead of all at once.
* `filter`: conditions, including device attributes, that narrow the audience to the people who also match them. It needs `recipients` or a non-empty list or data file; the recipients saved on the broadcast can't be narrowed.

```python
import time

from customerio import APIClient, Regions, TriggerBroadcastRequest

client = APIClient("your API key", region=Regions.US)

trigger = client.trigger_broadcast(
    broadcast_id,
    TriggerBroadcastRequest(
        phones=["+12065550101", "+14155550102"],
        phone_ignore_missing=True,
        data={"headline": "Our spring sale starts today"},
        scheduled_at=int(time.time()) + 3600,
    ),
)

print(client.get_broadcast_trigger_status(broadcast_id, trigger["id"])["trigger"])
print(client.get_broadcast_trigger_errors(broadcast_id, trigger["id"], limit=50)["errors"])

client.cancel_broadcast_trigger(broadcast_id, trigger["id"])
```

The API accepts one trigger request every 10 seconds across the workspace and answers 429 to the next one.

With the one key `Client`, the same calls are on `cio.api_client`, for example `cio.api_client.trigger_broadcast(broadcast_id)`.

## Read and update one-time sends

You can look up your one-time sends (called newsletters in the API), their content variants, metrics and messages, change their variants, translations and A/B test groups, and create, send, schedule and delete them, using the `APIClient` with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Ids are the numeric ids of the one-time send and of its content variants. A `language` is a code like `"fr"`; an empty string means the default language.

* `list_newsletters(...)`: the one-time sends in the workspace. It takes `start` (the `next` cursor from the previous page), `limit` (up to 100) and `sort` (`"asc"` or `"desc"`).
* `get_newsletter(newsletter_id)`: one one-time send.
* `get_newsletter_contents(newsletter_id)`: its content variants, one per language in a multi-language message or per message in an A/B test.
* `get_newsletter_content(newsletter_id, content_id)`: one variant.
* `get_newsletter_language(newsletter_id, language)`: the variant in one language. The API answers 400 when there is none.
* `get_newsletter_messages(newsletter_id, ...)`: the messages it sent. It takes `start` (the `next` cursor from the previous page), `limit`, `metric`, `start_ts`, `end_ts` and `get_tracked_responses`.
* `get_newsletter_metrics(newsletter_id, ...)`: delivery metrics over time. It takes `period` (`"hours"`, `"days"`, `"weeks"` or `"months"`) and `steps`.
* `get_newsletter_metrics_links(newsletter_id, ...)`: link clicks over time. It takes `period`, `steps` and `unique`, `True` to count each person's clicks once.
* `get_newsletter_content_metrics(newsletter_id, content_id, ...)` and `get_newsletter_content_metrics_links(newsletter_id, content_id, ...)`: the same for one variant. Both take `period` and `steps`, and `get_newsletter_content_metrics_links` also takes `unique`.

The filters are optional keyword-only arguments, left out of the request when `None`. Each call returns the API's JSON as a dict.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

newsletter = client.list_newsletters(limit=10, sort="desc")["newsletters"][0]
print(newsletter["id"], newsletter["name"])

for content in client.get_newsletter_contents(newsletter["id"])["contents"]:
    print(content["id"], content["language"])

metrics = client.get_newsletter_metrics(newsletter["id"], period="days", steps=7)
print(metrics["metric"]["series"])

page = client.get_newsletter_messages(newsletter["id"], limit=10, metric="opened")
print(len(page["messages"]), page.get("next"))
```

To change a one-time send before it's sent, these take a dict of content fields, such as `subject`, `body` and `preheader_text`:

* `update_newsletter_content(newsletter_id, content_id, content)`: change one variant. Only the fields you send change. Returns `{"content": {...}}`.
* `create_newsletter_language(newsletter_id, content)`: add a translation. `content` holds the new variant's `language` and the content its channel requires, or the API answers 422: an email needs `subject` and `body`. Optional fields you leave out are copied from the default variant untranslated. Returns `{"newsletter": {...}}`, with the new variant in `content_ids`.
* `update_newsletter_language(newsletter_id, language, content)`: change the variant in one language, like `update_newsletter_content`. An empty `language` updates the default language. Returns `{"content": {...}}`.
* `delete_newsletter_language(newsletter_id, language)`: remove a translation. The default language can't be removed, so `language` can't be empty. Returns `None`.
* `get_newsletter_test_groups(newsletter_id)`: the A/B test groups, each with its `id` and `content_ids`.
* `create_newsletter_test_group(newsletter_id)`: add a test group, a copy of the current content. Returns `{"newsletter": {...}}`.
* `get_newsletter_test_group_language(newsletter_id, test_group_id, language)`, `create_newsletter_test_group_language(newsletter_id, test_group_id, content)`, `update_newsletter_test_group_language(newsletter_id, test_group_id, language, content)` and `delete_newsletter_test_group_language(newsletter_id, test_group_id, language)`: the same translation calls for one test group. Use these once a one-time send has A/B test groups.

```python
client.create_newsletter_language(
    newsletter_id,
    {"language": "fr", "subject": "Quoi de neuf", "body": "<p>Bonjour</p>"},
)

client.update_newsletter_language(newsletter_id, "fr", {"subject": "Quoi de neuf cette semaine"})

group = client.get_newsletter_test_groups(newsletter_id)["test_groups"][0]
client.update_newsletter_test_group_language(
    newsletter_id, group["id"], "", {"subject": "What's new this week"}
)
```

To create, send, schedule and delete one-time sends, these take a dict sent as given. `send_newsletter` and `schedule_newsletter` deliver messages to real people, the one-time send's whole audience, and so does `create_newsletter` with `send_now` or `scheduled_at`. Try them in a test workspace first.

* `create_newsletter(newsletter)`: create a one-time send. `newsletter` holds a `name` (required), the channel `type` (like `"email"`), the audience in either `recipients` (segment and attribute conditions, one outer `and` list with segments inside an `or` list) or `recipient_file_url` (a CSV of recipients), and the content its channel requires: an email needs `subject` and `body`. The audience can't change later. Without `send_now: True` or a future `scheduled_at` it's created as a draft. Returns `{"newsletter": {...}}` with the new one-time send's `id`. With `"trigger_mode": "api"` it creates a repeatable send instead (see [Trigger repeatable sends](#trigger-repeatable-sends)).
* `send_newsletter(newsletter_id, options=None)`: send a draft now. `options` takes optional send settings, like `{"rate_limit_email_rate": 1000, "rate_limit_time_period": 3600}` or `{"expires_after": 21600}`. The API answers 400 when it has already been sent. Returns `{"newsletter": {...}}`.
* `schedule_newsletter(newsletter_id, options)`: send a draft later, or move its scheduled time. `options` needs `scheduled_at`, an integer Unix timestamp in the future, and `timezone`, like `"America/New_York"`; it also takes `tz_match_enabled` (send at the same local time in each recipient's timezone), `expires_after` and the rate limit settings. `{"scheduled_at": 0}` deschedules it. Returns `{"newsletter": {...}}`.
* `delete_newsletter(newsletter_id)`: delete a one-time send with its content, settings and metrics. Returns `None`.

A missing `name`, a missing or non-integer `scheduled_at`, or a future `scheduled_at` without a `timezone` raises `CustomerIOException` before anything is sent.

```python
import time

created = client.create_newsletter(
    {
        "name": "Weekly update",
        "type": "email",
        "recipients": {"and": [{"or": [{"segment": {"id": 7}}]}]},
        "subject": "This week",
        "body": "<p>Here's what's new.</p>",
    }
)
newsletter_id = created["newsletter"]["id"]

# Sends to everyone in segment 7 at that time.
scheduled = client.schedule_newsletter(
    newsletter_id, {"scheduled_at": int(time.time()) + 3600, "timezone": "America/New_York"}
)
print(scheduled["newsletter"]["send_state"])

client.schedule_newsletter(newsletter_id, {"scheduled_at": 0})
client.delete_newsletter(newsletter_id)
```

With the one key `Client`, the same calls are on `cio.api_client`, for example `cio.api_client.list_newsletters()`.

## Trigger repeatable sends

You can create and activate a repeatable send (called a newsletter in the API), trigger it and cancel its triggers using the `APIClient` with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Ids are the numeric ids of the repeatable send and of the trigger.

To create one, call `create_newsletter` with `"trigger_mode": "api"`, `recipients` and the content its channel requires. The API refuses `send_now`, `scheduled_at`, `recipient_file_url` and `deduped` on a repeatable send, and answers 400 to a `trigger_mode` other than `"api"` or `"none"` (the default, a one-time send). The returned newsletter has `trigger_mode` and `trigger_activated_at`, which is `None` until you activate it.

* `activate_newsletter(newsletter_id)`: activates a repeatable send so you can trigger it, and returns `{"newsletter": {...}}` with `trigger_activated_at` set. The repeatable send needs a valid channel, at least one template and a sender. The API answers 400 when it is already active, canceled, not created with `"trigger_mode": "api"`, missing one of those, or uses a setting repeatable sends do not support, 402 when the Flex wallet cannot pay for it, and 404 when it does not exist.
* `trigger_newsletter(newsletter_id, request=None)`: sends the repeatable send and returns `{"id": ...}`, the trigger id. `request` is a `TriggerNewsletterRequest` or a dict with the same keys. Without one, or without an audience in it, it goes to the people who match the conditions you set on the repeatable send; the API answers 422 when it has none. The repeatable send must be active and not paused, or the API answers 400.
* `cancel_newsletter_trigger(newsletter_id, trigger_id)`: cancels a trigger and returns `{"id": ..., "cancelled_at": ...}`. A trigger that has not started never sends, and one that is sending with a rate limit stops at its next batch. Cancelling it again returns the time of the first cancel. The API answers 404 when the trigger does not exist for this repeatable send, and 409 when it already ended or expired, or is sending without a rate limit.

`TriggerNewsletterRequest` takes keyword arguments, and only the ones you set are sent:

* The audience, at most one of: `recipients` (conditions evaluated when the trigger sends), `ids`, `emails`, `phones` (matched to the `phone` attribute; include the country code), `per_user_data` (a list of dicts with an `id`, `email` or `phone` and that person's `data`) and `data_file_url` (a JSON Lines file with one such entry per line). Passing more than one raises `CustomerIOException`. The people must already exist in your workspace, the lists take up to 10,000 people, and an empty list is refused with a 422.
* `data`: values for the message's Liquid, as `{{trigger.<key>}}`.
* `id_ignore_missing`, `email_ignore_missing`, `phone_ignore_missing`: `True` skips people who don't exist instead of failing the trigger. `email_add_duplicates`, `phone_add_duplicates`: `True` sends to every person who holds an address or number instead of failing the trigger. The phone flags also apply to the `phone` key in `per_user_data` and `data_file_url` entries.
* `scheduled_at`: a Unix timestamp in seconds to send at, instead of now. `expires_after`: seconds after the send starts past which unsent messages are discarded, up to 30 days; unset uses the expiry of the repeatable send. `rate_limit`: a dict like `{"rate": 1000, "period": "hour"}` to send at that rate instead of all at once; unset uses the rate limit of the repeatable send.
* `filter`: conditions, including device attributes, that limit the audience to the people who also match them. Send it with `recipients`, a non-empty list or `data_file_url`, or the API answers 422.

```python
import time

from customerio import APIClient, Regions, TriggerNewsletterRequest

client = APIClient("your API key", region=Regions.US)

created = client.create_newsletter(
    {
        "name": "Order shipped",
        "type": "email",
        "trigger_mode": "api",
        "recipients": {"and": [{"or": [{"segment": {"id": 7}}]}]},
        "subject": "Your order shipped",
        "body": "<p>{{trigger.headline}}</p>",
        "from_id": 2,
    }
)
newsletter_id = created["newsletter"]["id"]

client.activate_newsletter(newsletter_id)

trigger = client.trigger_newsletter(
    newsletter_id,
    TriggerNewsletterRequest(
        ids=["42", "43"],
        id_ignore_missing=True,
        data={"headline": "Our spring sale starts today"},
        scheduled_at=int(time.time()) + 3600,
    ),
)

client.cancel_newsletter_trigger(newsletter_id, trigger["id"])
```

The API accepts one trigger request every 10 seconds across the repeatable sends and broadcasts in your workspace, and answers 429 to the next one. It also answers 429 while a repeatable send has 5 unfinished triggers, and 422 when the repeatable send uses the Daily ramp rate limit.

With the one key `Client`, the same calls are on `cio.api_client`, for example `cio.api_client.trigger_newsletter(newsletter_id)`.

## Read collections

Collections are tables of data, like a product catalog, that your messages can use. The `APIClient` reads them with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). A `collection_id` is the collection's numeric id; write and source ids are strings.

* `list_collections()`: the collections in the workspace, each with its `id`, `name` and `schema`.
* `get_collection(collection_id)`: one collection, without its rows.
* `get_collection_content(collection_id, ...)`: the collection's rows, as `{"rows": [...], "next_cursor": "..."}`. It takes `limit` (rows per page, up to 1000) and `cursor` (the `next_cursor` from the previous page) to read a page, or `keys`, a list of the keys of the rows to read, for a collection with a key field. With `keys` the API ignores `limit` and `cursor`, and reads a single key holding a comma as a comma-separated list of keys. `next_cursor` is absent on the last page and on reads by key. Without options it reads the whole collection: the API answers that as JSON Lines, one row per line, and the call returns those rows in the same `{"rows": [...]}` shape, `[]` when there are none. The API answers 400 when a collection is too large to read whole.
* `get_collection_write(collection_id, write_id)`: the result of a write to the collection, kept for 24 hours.
* `get_collection_sync(collection_id)`: the collection's sync from a collection source, with the last file loaded and the last error. The API answers 404 when the collection has no sync.
* `get_collection_sync_rejects(collection_id, ...)`: the rows of synced files that couldn't be loaded. It takes `limit` (up to 1000) and `cursor`.
* `list_collection_sources()` and `get_collection_source(source_id)`: the cloud storage buckets connected as collection sources, without their credentials.

The options are keyword-only, left out of the request when `None`. An empty `keys` list raises `CustomerIOException` before anything is sent. Each call returns the API's JSON as a dict.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

collection = next(c for c in client.list_collections()["collections"] if c["name"] == "products")

# A small collection, read whole.
for row in client.get_collection_content(collection["id"])["rows"]:
    print(row["sku"])

# Any collection, a page at a time.
cursor = None
while True:
    page = client.get_collection_content(collection["id"], limit=500, cursor=cursor)
    for row in page["rows"]:
        print(row["sku"])
    cursor = page.get("next_cursor")
    if cursor is None:
        break

# Rows by key, when the collection has a key field.
rows = client.get_collection_content(collection["id"], keys=["A-100", "A-101"])["rows"]
```

With the one key `Client`, the same calls are on `cio.api_client`, for example `cio.api_client.list_collections()`.

### Create and update collections

These take a dict sent as given (a list of row dicts for `update_collection_content`) and return the API's JSON as a dict:

* `create_collection(collection)`: create a collection. `collection` holds a `name` (required), the rows in either `data` (a list of row dicts) or `url` (a CSV or JSON file), and optionally `key_field`, the field that holds each row's unique key, and `delete_field`, a field that marks a row for deletion. Returns `{"collection": {...}}` with the new collection's `id`.
* `update_collection(collection_id, updates)`: rename a collection, replace its rows with `data` or `url`, or change `key_field` or `delete_field` (an empty string removes one). A change to `key_field` or `delete_field` is queued: the API answers 202 with `{"collection": {...}, "write": {...}}`, and `get_collection_write` reads how it ends.
* `update_collection_content(collection_id, content)`: replace all of a collection's rows with `content`, a list of row dicts, sent as a JSON array. A replace that doesn't finish in time is queued: the API answers 202 with `{"collection": {...}, "write": {...}}`, and `get_collection_write` reads how it ends.
* `submit_collection_write(collection_id, write)`: add, update or delete rows by key, for a collection with a key field. `write` holds the rows in `data`, a file at a `url`, or a file in a collection source as `source_id` and `path`. A row that sets the delete field to `True` deletes the row with its key. The API queues the write and answers 202 with `{"write": {"id": ..., "state": "queued"}}`.
* `delete_collection(collection_id)`: delete a collection and its rows. Returns `None`.
* `create_collection_source(source)`: connect an Amazon S3, Google Cloud Storage or Azure Blob Storage bucket as a collection source, with `name`, `provider` (`"s3"`, `"gcs"` or `"azure"`) and `credentials` (all three required), and `bucket`, `prefix` and `region`. The API reads the bucket before saving the source.
* `check_collection_source(source_id)`: check that a source's credentials can still read its bucket. `delete_collection_source(source_id)` deletes a source and returns `None`.
* `set_collection_sync(collection_id, sync)`: load new or changed files from a source folder on a schedule. `sync` holds `source_id` (required), `prefix` and `poll_hours` (1 to 24). `poll_collection_sync(collection_id)` checks the folder now, and `delete_collection_sync(collection_id)` stops the sync and returns `None`.

A body that isn't a dict, `content` that isn't a list, or a missing `name` or `source_id` raises `CustomerIOException` before anything is sent.

```python
created = client.create_collection(
    {"name": "products", "key_field": "sku", "data": [{"sku": "A-100", "price": 19}]}
)
collection_id = created["collection"]["id"]

client.update_collection_content(
    collection_id, [{"sku": "A-100", "price": 21}, {"sku": "A-101", "price": 24}]
)

write = client.submit_collection_write(collection_id, {"data": [{"sku": "A-102", "price": 30}]})
print(client.get_collection_write(collection_id, write["write"]["id"])["write"]["state"])

client.delete_collection(collection_id)
```

## Manage assets

Assets are the images and PDFs in your workspace's asset library, organized in folders. The `APIClient` uploads, reads, renames, moves and deletes them with an [app key](https://customer.io/docs/managing-credentials#app-api-keys). Asset and folder ids are numeric.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

folder = client.create_asset_folder({"name": "Banners"})["folder"]

with open("banner.png", "rb") as f:
    asset = client.create_asset(f, "banner.png", parent_folder_id=folder["id"])["asset"]
print(asset["path"])

client.update_asset(asset["id"], {"name": "hero.png"})
for item in client.list_assets(parent_folder_id=folder["id"])["assets"]:
    print(item["id"], item["name"], item["size"])

client.delete_asset(asset["id"])
client.delete_asset_folder(folder["id"])
```

* `create_asset(data, filename, ...)` uploads a file as `multipart/form-data` and returns `{"asset": {...}}`, with its `id` and `path`, the URL it's served from. `data` is `bytes` or a file opened in binary mode. The API accepts BMP, JPEG, PNG and GIF images and PDFs, up to 2 MB, and images up to 4096px on a side. It takes the keyword-only `name` (defaults to `filename`), `parent_folder_id` (the root when `None`) and `content_type`, which otherwise comes from the extension of `filename`.
* `list_assets(...)` and `list_asset_folders(...)` return a page of assets or folders with `meta.pagination` (`page`, `limit`, `total`). They take the keyword-only `parent_folder_id` (that folder and its subfolders), `direct_descendants_only` (`True` for only the direct children), `page` (from 1) and `limit` (1 to 10000, default 1000).
* `get_asset(asset_id)` returns `{"asset": {...}}` and `get_asset_folder(folder_id)` returns `{"folder": {...}}`.
* `create_asset_folder(folder)` takes a dict with `name` (required) and `parent_folder_id`, and returns `{"folder": {...}}`.
* `update_asset(asset_id, updates)` and `update_asset_folder(folder_id, updates)` take a dict with `name`, `parent_folder_id` or both; a `parent_folder_id` of `None` moves it to the root. The file itself can't be changed. Both return `None`.
* `delete_asset(asset_id)` and `delete_asset_folder(folder_id)` return `None`. An asset in use can't be deleted, and a folder only when it's empty.

A missing `data`, `filename` or folder `name`, or a body that isn't a dict, raises `CustomerIOException` before anything is sent. With the one key `Client`, the same calls are on `cio.api_client`.

## Read sender identities

Senders are who your messages are "from". The `APIClient` reads them with an [app key](https://customer.io/docs/managing-credentials#app-api-keys); sender ids are numeric.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

# Every sender that isn't hidden, newest first, 50 at a time.
start = None
while True:
    page = client.list_sender_identities(start=start, limit=50, sort="desc", hidden=False)
    if not page["sender_identities"]:
        break
    for sender in page["sender_identities"]:
        print(sender["id"], sender["address"], sender["template_type"])
    start = page["next"]
```

* `list_sender_identities(...)` returns `{"sender_identities": [...], "next": ...}`. It takes the keyword-only `start` (the `next` cursor from a previous page), `limit` (up to 100, default 10), `sort` (`"asc"`, the default, or `"desc"`, by id) and `hidden`. `hidden` is a filter: `True` returns only hidden senders, `False` only the ones that aren't hidden, and leaving it out returns both. Every page that has senders carries a `next`, so paging ends on an empty page.
* `get_sender_identity(sender_id)` returns `{"sender_identity": {...}}`.
* `get_sender_identity_used_by(sender_id)` returns `{"campaigns": [...], "sent_newsletters": [...], "draft_newsletters": [...]}`. `campaigns` holds one id for each campaign or API-triggered broadcast message that uses the sender (not campaign or action ids); `sent_newsletters` and `draft_newsletters` hold the content ids of the one-time send variants that use it (a one-time send's `content_ids`), not newsletter ids. A list with nothing in it may be `None`.

The API answers 404 for an unknown sender, and `get_sender_identity_used_by` also answers 404 for a sender nothing uses; both raise `CustomerIOException` with `status_code` 404. A missing `sender_id` raises `CustomerIOException` before anything is sent. With the one key `Client`, the same calls are on `cio.api_client`.

## Read the subscription center

The `APIClient` reads your subscription center's topics and channels with an [app key](https://customer.io/docs/managing-credentials#app-api-keys), and creates links to a person's standalone subscription center page.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

for topic in client.list_subscription_topics()["topics"]:
    print(topic["identifier"], topic["name"], topic["subscribed_by_default"])

for channel in client.list_subscription_channels()["channels"]:
    print(channel["type"], channel["name"], channel["subscribed_by_default"])

# A link to person 5's subscription center, valid for 24 hours.
link = client.get_subscription_center_token("5")
print(link["url"])
```

* `list_subscription_topics()` returns `{"topics": [...]}`, each with `id`, `identifier` (`topic_<id>`), `name`, `description` and `subscribed_by_default`.
* `list_subscription_channels()` returns `{"channels": [...]}`, each with `id`, `type` (such as `email`, `twilio` for SMS, `push` or `web_push`), `name`, `description` and `subscribed_by_default`.
* `get_subscription_center_token(customer_id)` returns `{"token": ..., "url": ...}`; `url` is the link, ready to use.

Both lists are empty when the workspace has no topics or no channel options. `get_subscription_center_token` takes the person's id or their `cio_id` without a `cio_` prefix. The API doesn't look people up by email address or by a `cio_`-prefixed `cio_id`; those, and an id that matches nobody, answer 400, raised as `CustomerIOException` with `status_code` 400. A missing `customer_id` raises `CustomerIOException` before anything is sent. With the one key `Client`, the same calls are on `cio.api_client`.

## List Customer.io's IP addresses

The `APIClient` lists the IP addresses Customer.io sends from, for allowlisting.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

for address in client.list_ip_addresses()["ip_addresses"]:
    print(address)
```

`list_ip_addresses()` returns `{"ip_addresses": [...]}`, each item an IP address as a plain string, such as `"35.188.196.183"`. It takes no parameters. With the one key `Client`, the same call is on `cio.api_client`.

## Manage ESP suppressions

The `APIClient` looks up, lists, adds and removes the addresses your email service provider (ESP) suppressed because of bounces or spam reports.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

found = client.search_suppression("person@example.com")
if found["suppressions"]:
    print(found["category"], found["suppressions"][0]["reason"])

# Every bounced address on one sending domain, 1000 at a time.
start = None
while True:
    page = client.list_domain_suppressions("mail.example.com", "bounces", limit=1000, start=start)
    for suppression in page["suppressions"]:
        print(suppression["email"], suppression["created"])
    start = page.get("next")
    if not page["suppressions"] or not start:
        break

client.create_suppression("bounces", "person@example.com")
client.delete_suppression("bounces", "person@example.com")
```

* `search_suppression(email)` checks the bounces and spam reports on all of your sending domains. A match returns `{"category": ..., "suppressions": [...]}`; when the address isn't suppressed, `suppressions` is `None` and there is no `category`.
* `list_suppressions(suppression_type, ...)` returns `{"category": ..., "suppressions": [...]}` for `"bounces"`, `"spam_reports"`, `"blocks"` or `"invalid_emails"`; only bounces and spam reports return addresses. It takes the keyword-only `limit` (up to 1000, default 100), `offset` and `domain` (one sending domain).
* `list_domain_suppressions(domain, suppression_type, ...)` returns one page of `"bounces"` or `"spam_reports"` on one sending domain, `{"category": ..., "suppressions": [...], "next": ...}`. It takes the keyword-only `limit` (up to 1000, default 100), `email` (one address, no paging) and `start` (the previous page's `next`); a page with no addresses, or no `next`, is the end. It's faster than `list_suppressions` for a large list.
* `create_suppression(suppression_type, email)` suppresses an address at the ESP on every sending domain and returns `{}`. The person stays in your workspace; only the ESP blocks email to the address.
* `delete_suppression(suppression_type, email)` removes it and returns `None`; removing an address that isn't on the list succeeds too.

Each suppression has `created` (a Unix timestamp), `email`, `reason` and `status`, and `category` is `"bounces"` or `"spam_reports"`. Only `"bounces"` and `"spam_reports"` can be added or removed. The API answers 400 for a write to another type or a domain list of another type, and 404 for a domain that isn't one of your sending domains, raised as `CustomerIOException` with that `status_code`. A missing argument raises `CustomerIOException` before anything is sent. With the one key `Client`, the same calls are on `cio.api_client`.

## Describe attributes and events in the data index

The `APIClient` adds attributes and events to your workspace's data index, or updates the ones it has, with a description of what each means. Descriptions help Customer.io's AI tools understand your data. These calls describe your data; to set attributes on people or send events, use the Track or Pipelines API.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

client.batch_update_attributes([{"name": "plan", "description": "The person's plan."}])
client.batch_update_events([{"name": "purchase_completed", "description": "A paid order."}])
```

* `batch_update_attributes(attributes)` takes a list of dicts with `name` (required), `description` (optional, up to 255 characters) and `privacy_level` (optional: `0` not sensitive, `1` sensitive). Only accounts with sensitive attributes, a Premium plan feature, can set `privacy_level`; for other accounts the API refuses it.
* `batch_update_events(events)` takes a list of dicts with `name` (required) and `description` (optional, up to 255 characters).

Each call takes 1 to 100 items, adds the names the data index doesn't have yet and updates the ones it has, and returns `None` (the API answers 204 No Content). A new attribute or event shows in the Data Index once a person has the attribute or performs the event. The API answers 422 for more than 100 items, an item without a `name`, a `description` over 255 characters or a refused `privacy_level`, raised as `CustomerIOException` with that `status_code`. A list that is empty or holds something other than dicts raises `CustomerIOException` before anything is sent. With the one key `Client`, the same calls are on `cio.api_client`.

## List the workspaces in your account

The `APIClient` lists the workspaces in your account, not only the one your API key belongs to, with each workspace's counts.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

for workspace in client.list_workspaces()["workspaces"]:
    print(workspace["name"], workspace["messages_sent"])
```

`list_workspaces()` returns `{"workspaces": [...]}`. Each workspace has its `id`, `name`, `messages_sent` (messages sent via any channel in the current billing period), `billable_messages_sent` (emails sent that count toward billing in the current billing period), `people`, `object_types` and `objects` (the current counts of people profiles, object types and object profiles in the workspace). Customer.io caches these counts, so they can be up to two hours old. It takes no parameters. With the one key `Client`, the same call is on `cio.api_client`.

## Read audit logs

The `APIClient` reads the audit log of the workspace your key belongs to, like changes to automations, segments and imports, and, with an audit log key, the account-wide audit log.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

page = client.list_audit_logs(object_type="Segment", action="created", limit=50)
while True:
    for entry in page["data"]:
        print(entry["id"], entry["object_type"], entry["object_id"], entry["action"])
    if not page["pagination"]["next_cursor"]:
        break
    page = client.list_audit_logs(
        object_type="Segment",
        action="created",
        limit=50,
        cursor=page["pagination"]["next_cursor"],
    )

entry = client.get_audit_log(1234)["data"]
```

`list_audit_logs()` returns a page, newest first: `{"data": [...], "users": [...], "pagination": {"limit": ..., "sort_order": ..., "next_cursor": ...}}`, with `service_accounts` too when a service account is named. Pass `next_cursor` as `cursor` to get the next page; it is `0` on the last page, which can still hold entries. The options are keyword-only and left out of the request when `None`: `limit` (up to 100, default 20), `sort_order` (`"desc"` by default; `"asc"` with `cursor` set to the last `id` you received polls for new entries), `cursor`, `user_id`, `service_account_id`, `ip_addr` (a prefix), `start_time` and `end_time` (RFC 3339, like `"2026-11-01T00:00:00Z"`), `object_type` (like `"Segment"`), `object_id` (needs `object_type`), `action` (`"created"`, `"updated"` or `"deleted"`) and `attribute_name` (both need `object_type` or `object_id`), and `campaign_id` (needs `object_type="CampaignAction"`) and `campaign_type` (`"triggered_broadcast"` or `"exclude_triggered_broadcast"`, needs `object_type="Campaign"`). On large workspaces, filter by `object_type` and page with `cursor` rather than raising `limit`. `get_audit_log(audit_log_id)` returns `{"data": {...}}`, one entry; for an update it includes the fields that changed in `changed_from` and `changed_to`. Results cover the audit log history your plan includes.

`list_account_audit_logs()` and `get_account_audit_log(audit_log_id)` read the account-wide audit log: sign-ins and failed sign-ins, team members, roles, API keys, and single sign-on (SSO) settings. They take the same options, without `campaign_id` and `campaign_type`, and return the same shapes. They need an [audit log key](https://docs.customer.io/accounts/audit-logs/#get-audit-logs-through-the-api), which works only while the team member who created it is an account admin; other App API keys get a 403, raised as `CustomerIOException` with that `status_code`. With the one key `Client`, all four calls are on `cio.api_client`.

## Live notifications

The `APIClient` starts, updates and ends iOS Live Activities and Android live notifications, and checks their status. `start_live_notification` returns the `instance_id` the other calls take. Send the complete `content_state` on every call: partial updates aren't supported.

```python
from customerio import APIClient, Regions

client = APIClient("your API key", region=Regions.US)

instance_id = client.start_live_notification(
    {
        "identifiers": {"id": "user_123"},
        "notification_type": "io.customer.livenotifications.segments",
        "attributes": {"header": "Order 1001"},
        "content_state": {"status": "Packed", "segmentsTotal": 4, "segmentsComplete": 1},
        "platform": "ios",
        "push_payload": {"alert": {"title": "Order 1001", "body": "Your order is packed"}},
    }
)["instance_id"]

client.update_live_notification(
    {
        "instance_id": instance_id,
        "content_state": {"status": "Out for delivery", "segmentsTotal": 4, "segmentsComplete": 3},
    }
)

client.end_live_notification(
    {
        "instance_id": instance_id,
        "content_state": {"status": "Delivered", "segmentsTotal": 4, "segmentsComplete": 4},
    }
)

print(client.get_live_notification(instance_id)["state"])
```

* `start_live_notification(request)` starts an activity for a person who already exists and returns `{"instance_id": ...}`. `request` is a dict sent as given: `identifiers` (exactly one of `id`, `email`, `phone` or `cio_id`, the ID Customer.io sets for the person without the `cio_` prefix; `cio_id` used to be called `internal`, and that name still works), `notification_type` (the reverse-DNS activity type your app registered with the SDK), `attributes` (static fields, at least one) and `content_state` (the initial dynamic content, at least one field) are required; `instance_id` (your own ULID for the activity, generated in the last 24 hours, a new one for each person and each activity; leave it out and Customer.io generates one), `device_id`, `platform` (`"ios"` or `"android"`), `app_identifier` (a bundle ID or package name, when your workspace has multiple apps), `push_payload` (`{"alert": {"title": ..., "body": ..., "sound": ...}}`, required for iOS), `deep_link`, `expiration` (a unix timestamp in seconds, at most 8 hours from now, for when Customer.io marks the activity `expired` and stops sending updates or ends for it; it doesn't change or remove anything on the phone; left out, `0` or a time in the past, the activity expires 8 hours after the start) and `stale_date` (a unix timestamp in seconds, in the future and at most 8 hours from now, for when the content goes out of date on an iPhone: iOS tells your app's widget, which chooses what to show; set it at least a few minutes ahead, because an iPhone doesn't show an activity that arrives after its `stale_date`) are optional. A start repeated with the same `instance_id` returns it again and doesn't start a second activity, so you can safely repeat a start you got no response to. On iOS this is a push-to-start, which requires iOS 17.2 or later; on Android the SDK renders an FCM data message.
* `update_live_notification(request)` pushes a new `content_state` to a running activity; `instance_id` and `content_state` are required, and `attributes`, `push_payload`, `deep_link` and `stale_date` are optional; an alert in `push_payload` needs both its `title` and `body`. `stale_date` is when the new content goes out of date on an iPhone, at most 8 hours from now; a time that has passed makes it out of date as soon as it arrives, and an update without `stale_date` clears the earlier one, so send it with every update. Android ignores `stale_date`.
* `end_live_notification(request)` ends a running activity; `instance_id` is required, and a final `content_state` (the default is the last one you sent), `attributes`, `push_payload`, `deep_link` and `dismissal_date` are optional. On iPhone, the final content can stay on the Lock Screen for up to 4 hours: `dismissal_date` is a unix timestamp in seconds, at most 4 hours from now, for when iOS removes it (`0` or a time in the past removes it right away; leave it out and iOS decides). Android ignores it.
* `get_live_notification(instance_id)` returns the activity's `state` (`"active"`, `"ended"`, `"expired"` or `"failed"`, with `failure_reason`), its `notification_type` and `platform`, its `started_at`, `ended_at` and `expires_at` timestamps, and its `last_delivery` (`{"id": ..., "operation": ..., "status": ..., "source": ..., "created_at": ...}` or `None`). A recently started activity can answer 404 until it's processed.

The API answers 400 for a malformed request, like a missing required field, a `cio_`-prefixed `cio_id` identifier, an `instance_id` that isn't a valid ULID (on a start, one made in the last 24 hours), an `expiration` more than 8 hours away, a `stale_date` that's negative or more than 8 hours away (on a start, one that isn't in the future) or a `dismissal_date` that's negative or more than 4 hours away, 404 for a person who doesn't exist, and 409 for a start whose `instance_id` you already used for another person or another `notification_type`, raised as `CustomerIOException` with that `status_code`. A `request` that isn't a dict, `identifiers` that aren't a dict, a missing `notification_type`, `attributes` or `content_state` on a start, or a missing `instance_id` raises `CustomerIOException` before anything is sent. With the one key `Client`, the same calls are on `cio.api_client`.

## Send data to the Pipelines API

The `PipelinesClient` sends identify, track, page, screen, group and alias calls to the [Pipelines API](https://docs.customer.io/integrations/api/cdp/), at `cdp.customer.io` (`cdp-eu.customer.io` in the EU). It sends one request per call, with no queue or background flush.

Create it with the secret key (`sk_…`) of your [Customer.io API integration](https://docs.customer.io/integrations/data-in/connections/http-api/); the region comes from the key. A secret key created without a source is refused by the Pipelines API until you attach one. A legacy Data Pipelines source write key works too, and defaults to `Regions.US`; pass `region=Regions.EU` for an EU workspace.

```python
import os

from customerio import PipelinesClient

cdp = PipelinesClient(os.environ["CIO_API_KEY"])

cdp.identify({"userId": "1", "traits": {"email": "customer@example.com", "plan": "pro"}})
cdp.track({"userId": "1", "event": "Order Completed", "properties": {"price": 23.45}})
cdp.page({"userId": "1", "name": "Pricing", "properties": {"path": "/pricing"}})
cdp.screen({"userId": "1", "name": "Settings"})
cdp.group({"userId": "1", "groupId": "acme-co", "traits": {"plan": "enterprise"}})
cdp.alias({"userId": "1", "previousId": "anon-abc-123"})
cdp.batch(
    [
        {"type": "identify", "userId": "1", "traits": {"plan": "pro"}},
        {"type": "track", "userId": "1", "event": "Subscribed"},
    ]
)
```

* Each call takes a dict sent as given, with the Pipelines field names, which are camelCase (`userId`, `anonymousId`, `groupId`, `previousId`, `messageId`), unlike the rest of this package.
* `identify`, `page` and `screen` need a `userId` or an `anonymousId`. `track` needs a `userId`, an `anonymousId` or a `groupId`, and an `event`. `group` needs a `groupId`, and adds the person to the group when you pass a `userId` or an `anonymousId`. `alias` needs a `userId` or an `anonymousId`, and a `previousId`. A missing field raises `CustomerIOException` before anything is sent.
* `batch` takes a non-empty list of these dicts, each with a `type` (`"identify"`, `"track"`, `"page"`, `"screen"`, `"group"` or `"alias"`), up to 500 KB in all. Each item is checked like its single call before anything is sent, and a bad item raises `CustomerIOException` naming its index, like `items[2]: groupId is required`.
* Each call, and each batch item, gets a `messageId` (a UUID), a `timestamp` (now, as an ISO-8601 string) and `context.library` when you don't set them. Set your own `messageId` to make a call idempotent, or `timestamp` to backfill; a `datetime` `timestamp` is sent as an ISO-8601 string.
* Each call returns the API's JSON as a dict and raises `CustomerIOException` on a status outside 2xx.

The constructor also takes:

* `strict_mode=True`: sends `X-Strict-Mode: 1`, so the API checks each payload and answers with an error status instead of accepting and dropping a malformed one.
* `default_context`: a dict of `context` values, like `{"ip": "...", "locale": "en-US"}`, sent with every call. A call's own `context` wins on a conflict.
* `url`: a base URL to use instead of the region's, including `/v1`, like `"https://cdp.example.com/v1"`. With an API key it must start with `https://`. A custom `Region` needs it.
* `retries`, `timeout`, `backoff_factor` and `use_connection_pooling`, as on the other clients.

## Notes
- The Customer.io Python SDK depends on the [`Requests`](https://pypi.org/project/requests/) library which includes [`urllib3`](https://pypi.org/project/urllib3/) as a transitive dependency.  The [`Requests`](https://pypi.org/project/requests/) library leverages connection pooling defined in [`urllib3`](https://pypi.org/project/urllib3/).  [`urllib3`](https://pypi.org/project/urllib3/) only attempts to retry invocations of `HTTP` methods which are understood to be idempotent (See: [`Retry.DEFAULT_ALLOWED_METHODS`](https://github.com/urllib3/urllib3/blob/main/src/urllib3/util/retry.py#L184)).  Since the `POST` method is not considered to be idempotent, any invocations which require `POST` are not retried.

- It is possible to have the Customer.io Python SDK effectively *disable* connection pooling by passing a named initialization parameter `use_connection_pooling` to either the `APIClient` class or `CustomerIO` class.  Setting this parameter to `False` (default: `True`) causes the [`Session`](https://github.com/psf/requests/blob/main/requests/sessions.py#L355) to be initialized and discarded after each request.  If you are experiencing integration issues where the cause is reported as `Connection Reset by Peer`, this may correct the problem.  It will, however, impose a slight performance penalty as the TCP connection set-up and tear-down will now occur for each request.

### Usage Example Disabling Connection Pooling
```python
from customerio import CustomerIO, Regions

cio = CustomerIO(site_id, api_key, region=Regions.US, use_connection_pooling=False)
```

## Running tests

Changes to the library can be tested by running `make test` from the parent directory.

## Thanks!

* [Dimitriy Narkevich](https://github.com/dimier) for creating the library.
* [EZL](https://github.com/ezl) for contributing customer deletes and improving README
* [Noemi Millman](https://github.com/sbnoemi) for adding custom JSON encoder
* [Jason Kraus](https://github.com/zbyte64) for event backfilling
* [Nicolas Paris](https://github.com/niparis) for better handling of NaN values
