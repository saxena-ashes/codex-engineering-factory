# Mobile approvals

ChatGPT mobile can open supported Codex desktop threads from the Remote tab
and lets the operator respond to approval requests there. OpenAI also
documents completion notifications that deep-link to a Codex chat.
Delivery of approval-specific push notifications for standalone
`codex exec` sessions was not verified. Test this separately with an
interactive desktop Codex thread on your paired device. See
[Remote engineering from your phone](https://developers.openai.com/blog/mastering-codex-remote-for-engineering)
and [ChatGPT Work and Codex](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex).

The runner uses non-interactive CLI sessions and records material product
and architectural decisions as escalations in its run log. Respond by
running a clarified request in the CLI. The factory does not depend on a
phone, desktop session, or notification delivery.
