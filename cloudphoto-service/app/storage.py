import os
from uuid import UUID

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from uuid6 import uuid7


class NotFound(Exception):
    pass


def checked(value, label):
    try:
        uid = UUID(value)
        if uid.version == 7 and str(uid) == value.lower():
            return str(uid)
    except (ValueError, AttributeError):
        pass
    raise NotFound(label)


class Storage:
    def __init__(self, web=False):
        self.meta = os.environ["META_BUCKET"]
        self.photos = os.environ["PHOTOS_BUCKET"]
        self.base = os.environ["PUBLIC_BASE"].rstrip("/") if web else f"https://{self.photos}"
        self.s3 = boto3.client(
            "s3", endpoint_url="https://storage.yandexcloud.net", region_name="ru-central1",
            aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
            config=Config(s3={"addressing_style": "path"}, request_checksum_calculation="when_required",
                          response_checksum_validation="when_required", connect_timeout=5, read_timeout=15)
        )

    def write_name(self, key, name):
        self.s3.put_object(Bucket=self.meta, Key=key, Body=name.encode("utf-8"),
                           ContentType="text/plain; charset=utf-8")

    def read_name(self, key, missing):
        try:
            item = self.s3.get_object(Bucket=self.meta, Key=key)
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("NoSuchKey", "404", "NotFound"):
                raise NotFound(missing) from exc
            raise
        with item["Body"] as stream:
            return stream.read().decode("utf-8")

    def ids(self, prefix):
        paginator = self.s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.meta, Prefix=prefix):
            for obj in page.get("Contents", []):
                suffix = obj["Key"][len(prefix):]
                if suffix and "/" not in suffix:
                    yield checked(suffix, "Неверный идентификатор в хранилище")

    def add_album(self, name):
        album = str(uuid7())
        self.write_name(f"albums/{album}", name)
        return {"id": album, "name": name}

    def album(self, album):
        album = checked(album, "Альбом не найден")
        return {"id": album, "name": self.read_name(f"albums/{album}", "Альбом не найден")}

    def albums(self):
        return sorted((self.album(i) for i in self.ids("albums/")), key=lambda a: a["name"])

    def photo(self, pid, name):
        return {"id": pid, "name": name, "link": f"{self.base}/photos/{pid}"}

    def add_photo(self, album, name, data):
        aid = self.album(album)["id"]
        pid = str(uuid7())
        self.s3.put_object(Bucket=self.photos, Key=f"photos/{pid}", Body=data, ContentType="image/jpeg")
        try:
            self.write_name(f"photos/{aid}/{pid}", name)
        except Exception:
            self.s3.delete_object(Bucket=self.photos, Key=f"photos/{pid}")
            raise
        return self.photo(pid, name)

    def list_photos(self, album):
        result = self.album(album)
        prefix = f"photos/{result['id']}/"
        items = [self.photo(i, self.read_name(prefix + i, "Фотография не найдена"))
                 for i in self.ids(prefix)]
        result["photos"] = sorted(items, key=lambda p: p["name"])
        return result

    def remove_pair(self, aid, pid):
        self.s3.delete_object(Bucket=self.photos, Key=f"photos/{pid}")
        self.s3.delete_object(Bucket=self.meta, Key=f"photos/{aid}/{pid}")

    def delete_photo(self, album, photo):
        aid = self.album(album)["id"]
        pid = checked(photo, "Фотография не найдена")
        self.read_name(f"photos/{aid}/{pid}", "Фотография не найдена")
        self.remove_pair(aid, pid)

    def delete_album(self, album):
        aid = self.album(album)["id"]
        for pid in list(self.ids(f"photos/{aid}/")):
            self.remove_pair(aid, pid)
        self.s3.delete_object(Bucket=self.meta, Key=f"albums/{aid}")
