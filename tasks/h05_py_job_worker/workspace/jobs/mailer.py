"""Email client interface: send(to, template, data). Raises MailError on transient failures."""


class MailError(Exception):
    pass
