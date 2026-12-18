import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cloudphoto-service" / "app"))
from storage import NotFound, Storage
from botocore.exceptions import BotoCoreError, ClientError


def main(args=None):
    parser = argparse.ArgumentParser(prog="cloudphoto", allow_abbrev=False)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--add-album", metavar="NAME")
    group.add_argument("--list-albums", action="store_true")
    group.add_argument("--add-photo", nargs=3, metavar=("ALBUM", "NAME", "PATH"))
    group.add_argument("--list-photos", metavar="ALBUM")
    group.add_argument("--delete-photo", nargs=2, metavar=("ALBUM", "PHOTO"))
    group.add_argument("--delete-album", metavar="ALBUM")
    a = parser.parse_args(args)
    try:
        store = Storage()
        if a.add_album is not None:
            if not a.add_album.strip():
                raise ValueError("Укажите имя альбома")
            store.add_album(a.add_album)
        elif a.list_albums:
            for item in store.albums():
                print(item["id"], item["name"], sep="\t")
        elif a.add_photo:
            album, name, path = a.add_photo
            if not name.strip() or not Path(path).is_file():
                raise ValueError("Проверьте имя фотографии и путь к файлу")
            with open(path, "rb") as stream:
                store.add_photo(album, name, stream)
        elif a.list_photos is not None:
            for item in store.list_photos(a.list_photos)["photos"]:
                print(item["id"], item["name"], item["link"], sep="\t")
        elif a.delete_photo:
            store.delete_photo(*a.delete_photo)
        else:
            store.delete_album(a.delete_album)
    except KeyError as exc:
        print(f"Отсутствует параметр {exc}", file=sys.stderr)
        return 1
    except (NotFound, OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    except (BotoCoreError, ClientError) as exc:
        print("Ошибка Object Storage", getattr(exc, "response", {}).get("Error", {}).get("Code", ""), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
