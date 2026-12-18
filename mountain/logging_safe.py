class PrivateFormatter(__import__("logging").Formatter):
    def format(self, record):
        import json

        return json.dumps(
            dict(
                level=record.levelname,
                logger=record.name,
                status=getattr(record, "status_code", None),
                timestamp=self.formatTime(record),
            )
        )
