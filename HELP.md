# Help

This project was developed using a bridge with firmware version `2.4.1`. The legacy
non-X bridge is also supported but with limited functionality.

The bridges are codenamed:

* `Bridge1` with `1.6` firmware or lower (legacy)
* `Bridge2` with `1.7.3` firmware or `2.x` (aka "X")
* `Bridge3` with `2.5.8` firmware

**Ensure that your firmware is up to date**. Some X bridges ship with old firmware.

> *Unfortunately there is no way to manually initiate firmware updates.
> If your devices does not have the 2.x firmware installed even if using a
> registered Nexa account, Contact [support](https://support.nexa.se/hc/sv/requests/new)*.
> From my understanding they establish a remote connection and can perform the firmware update.

## I can't connect

Ensure that you're connecting to the correct IP and with the correct credentials.

> The factory login is `nexa` / `nexa`.

## My bridge got a new IP address

Choose `Reconfigure` from the hamburger menu on the integration page and enter the new address.
Your devices, entities and automations are kept.

## Can I get shorter names ?

By default the names include the name of the bridge and the type of entity, for example
"Nexa Bridge X Kitchen Switch". Choose `Configure` on the integration page and turn off
"Include bridge name and entity type in names" to get just "Kitchen".

This applies to switches, lights and media players. Other entities, like sensors, only lose the
bridge name. Existing entity IDs and names you have set yourself are not changed.

## I don't see any sensor values

If you have registered a new device in the App/Web UI you have to reload the integration first.
This is done from the integration settings and the hamburger menu on the card shown on the page.
If it still does not show up, see [connection issues](#connection-issues);

Note that the Nexa Bridge in some cases does not expose all of your sensor values. It is not
a regular z-wave interface, but a custom API. There is an issue that tracks
[tested devices](https://github.com/andersevenrud/ha-nexa-bridge-x/issues/6).

## How do I remove devices that no longer exist ?

Reload the integration after removing the device from the App/Web UI. You can then delete it
from the hamburger menu on the device page.

Home Assistant shows the delete option for all devices, but the request is rejected if the
device still exists on the bridge.

## How do I use my stateless switches ?

You should be able to use the events `nexa_bridge_x_custom_event` for automation
where the `type` field contains the event from the device.

## How do I use my doorbell push button ?

The bridge only reports when the button is pushed, never when it is released, so the
binary sensor stays on after the first push. Use the event `nexa_bridge_x_custom_event`
with `type` set to `pushButton` for automation instead. It is fired on every push:

```yaml
triggers:
  - trigger: event
    event_type: nexa_bridge_x_custom_event
    event_data:
      device_id: <node id from the bridge>
      type: pushButton
```

The node ID can be found by listening to `nexa_bridge_x_custom_event` in
`Developer tools -> Events` while pushing the button.

## How do I use my remote control ?

The binary sensor only changes when you go from on to off or the other way around, so pushing
the same button several times is not noticeable. Use the event `nexa_bridge_x_custom_event`
with `type` set to `button` for automation instead. It is fired on every push, and `value` is
`true` for on and `false` for off:

```yaml
triggers:
  - trigger: event
    event_type: nexa_bridge_x_custom_event
    event_data:
      device_id: <node id from the bridge>
      type: button
      value: true
```

The node ID can be found in the same way as for the doorbell push button above.

## I'm still having issues. Help!

Create a [new issue on github](https://github.com/andersevenrud/ha-nexa-bridge-x/issues/new)
with a description of the problem and copies of any errors from HA logs, and preferrably data
dumps from your bridge.

There's also a [discord server](https://discord.gg/pcs9PSZkJ) where you can ask for help, but
using Github is always preferred.

Providing data dumps can be done with utilities like [Postman](https://www.postman.com/downloads/).

The most critical data comes from `http://<bridge-ip-address>/v1/info` and
`http://<bridge-ip-address>/v1/nodes` and can be accessed using `nexa` as both username
and password with Digest Authentication enabled.

**Some of this data can contain personal information (like location in the "info"), so make sure
to censor this before attaching to the issue.**

### Enabling debug logs

This can be viewed from `Settings -> System -> Logs -> LOAD FULL LOGS`.

For more verbose information from this integration, add the following
to your `configuration.yaml` file:

```yaml
logger:
  logs:
    custom_components.nexa_bridge_x: debug
```
