# WhatsApp Notify Buildkite Plugin

[![Tests](https://github.com/arabybot/whatsapp-notify-buildkite-plugin/actions/workflows/tests.yml/badge.svg)](https://github.com/arabybot/whatsapp-notify-buildkite-plugin/actions/workflows/tests.yml)

Tells your team on WhatsApp how a step ended: the pipeline, the branch, the last change with its author, and the link to the build. The message comes from your own business number through [ArabyBot](https://arabybot.com/?lang=en) and Meta's official WhatsApp Business API, so there is no phone to keep connected.

What arrives:

> [FAILED] nile/shop main
>
> Deploy: Add Meeza cards (Sara) https://buildkite.com/nile/shop/builds/12

## Example

```yaml
steps:
  - label: Deploy
    command: ./deploy.sh
    plugins:
      - arabybot/whatsapp-notify#v1.0.0:
          to: "201001234567"
          template: build_result
```

It writes to you only when the step fails. To hear about every run, and to reach more than one phone:

```yaml
steps:
  - label: Deploy
    command: ./deploy.sh
    plugins:
      - arabybot/whatsapp-notify#v1.0.0:
          to:
            - "201001234567"
            - "966501234567"
          on: always
          template: build_result
          language: ar
          key-secret: arabybot-key
```

## Set up

1. **Your number.** [Create an ArabyBot account](https://arabybot.com/?lang=en) and connect your WhatsApp Business number. Under *Developer tools* create a send key, which starts with `abk_`. ArabyBot is a paid service, and Meta charges template messages by the recipient's country.
2. **The key.** Set `ARABYBOT_KEY` in the agent's `environment` hook, or keep it as a [Buildkite secret](https://buildkite.com/docs/pipelines/security/secrets/buildkite-secrets) and name that secret in `key-secret`. Never write the key in the pipeline itself.
3. **The template.** WhatsApp delivers a business message at any hour only when it uses a template Meta approved. Create one in the *utility* category with two variables, and put its name in `template`:

   > Build result: {{1}}
   > Details: {{2}}
   > Sent by your build system.

The guide to [WhatsApp notifications from a build pipeline](https://arabybot.com/integrations/github-actions?lang=en) shows the same template step by step, in English, Arabic and French.

## Configuration

### `to` (required, string or array)

The phones to write to, with their country codes, such as `201001234567`.

### `on` (optional, string)

`failure`, `success` or `always`. The default is `failure`.

### `template` (optional, string)

The name of an approved template with two variables. Without it a plain text goes out, which WhatsApp delivers only within 24 hours of that person's last message to your number.

### `language` (optional, string)

The template's language. The default is `en`.

### `from` (optional, string)

The number to send from, when your account has more than one.

### `key-env` (optional, string)

The environment variable that holds the send key. The default is `ARABYBOT_KEY`.

### `key-secret` (optional, string)

The name of a Buildkite secret that holds the send key. It is used in place of `key-env`.

## Good to know

- **The step keeps its own result.** When a message cannot be sent, the reason is in the log and the step ends as it would have without the plugin.
- **No message twice.** A send that fails for a moment is tried again, and ArabyBot recognises the same message.
- **The log is safe to share.** Phones are shortened in it and the key is never written.
- **A cancelled job** is announced as `CANCELLED` by agents that say so, and as `FAILED` by older ones.
- The agent needs `bash` and `curl`, and has to reach `https://app.arabybot.com`.

The same messages are available for [GitHub Actions, GitLab CI, Woodpecker and Drone](https://github.com/arabybot/ci-whatsapp), and for alerts from [Zabbix](https://arabybot.com/integrations/zabbix?lang=en), [Checkmk](https://arabybot.com/integrations/checkmk?lang=en) and [Prometheus](https://arabybot.com/integrations/prometheus?lang=en).

## Developing

`python3 tests/test_hook.py` runs the hook as the agent does, against a stand-in for the API.

## License

MIT, see [LICENSE](LICENSE). Questions: support@arabybot.com
