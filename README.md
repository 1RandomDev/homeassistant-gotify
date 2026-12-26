# Gotify Notifications

The `gotify` notification platform enables you to easily send notifications with a custom priority and extra information via [Gotify](https://gotify.net/).

### Installation
#### HACS
You can easily install and update the integration using [HACS](https://hacs.xyz/). Click the 3 dots and "Custom repositories", then enter `https://github.com/1RandomDev/homeassistant-gotify` as repository and select type `Integration`. After clicking "Add" the Gotify Notifications integration should be downloadable in the store.
#### Manual
If you want to install it manually just download the repository as zip and extract it into `<ha_config_dir>/custom_components/`.

### Configuration
This integration exposes itself as a [notifications integration](https://www.home-assistant.io/integrations/notify/). Servers can be configured in the UI, in YAML or both at the same time. Every server gets its own action named after it, e.g. `notify.my_gotify` for "my gotify", so each name can only be used once.

#### UI
Go to "Settings" > "Devices & services" > "Add integration" and search for "Gotify Notifications". Repeat this for every server or application you want to add. The settings can be changed later by selecting "Reconfigure" in the menu of the entry.

#### YAML
Add the following snippet to the `configuration.yaml` file and restart Home Assistant:
```yaml
notify:
  - name: "my gotify"
    platform: gotify
    url: <gotify_url>
    token: <gotify_token>
    verify_ssl: true # optional, default true
    msg_blacklist:   # optional, discard message if the text equals one of this strings
      - TTS
```
Servers configured in YAML are also listed in the UI, marked with "(YAML)", but can only be changed in the `configuration.yaml` file. If you delete such an entry in the UI, it is created again on the next restart. To remove the server permanently, remove it from the YAML configuration.

Replace `<gotify_url>` and `<gotify_token>` with the url of your Gotify instance and the application token to be used.

### Usage
This integration accepts the same values as the official Gotify API. For a full list of extras that can be added to a notification refer to the [Gotify docs](https://gotify.net/docs/msgextras). Here a few examples:

#### Simple text message
```yaml
action:
  - service: notify.my_gotify
    data:
      message: "This is a test message."
```

#### Message with title and priority
```yaml
action:
  - service: notify.my_gotify
    data:
      message: "This is a test message."
      title: "Gotify Test"
      data:
        priority: 10
```

#### Message with click event
```yaml
action:
  - service: notify.my_gotify
    data:
      message: "This is a test message."
      title: "Gotify Test"
      data:
        priority: 10
        extras:
          'client::notification':
            click:
              url: https://www.home-assistant.io/
```

##### Message with image
```yaml
action:
  - service: notify.my_gotify
    data:
      message: "This is a test message."
      title: "Gotify Test"
      data:
        priority: 10
        extras:
          'client::notification':
            bigImageUrl: https://placekitten.com/400/300
```

### License
The whole project is under the [GPL-3 license](https://www.gnu.org/licenses/gpl-3.0.html).

The icon in `custom_components/gotify/brand` is based on the [Gotify logo](https://github.com/gotify/logo), which is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It was cropped and resized. The original Go gopher was designed by [Renee French](https://reneefrench.blogspot.com/).
