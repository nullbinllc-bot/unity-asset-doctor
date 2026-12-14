"""Create a small synthetic project for exploring scanner findings."""

import argparse
from pathlib import Path
import struct
import zlib


def create_demo(root):
    if root.exists():
        raise ValueError("Choose a new directory; demo creation never overwrites existing files")
    assets = root / "Assets"
    assets.mkdir(parents=True)

    def write(name, content, guid=None):
        target = assets / name
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")
        if guid:
            Path(str(target) + ".meta").write_text("fileFormatVersion: 2\nguid: " + guid + "\n", encoding="utf-8")

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    write("Lobby.prefab", "%YAML 1.1\nMaterial: {fileID: 2100000, guid: " + "b" * 32 + ", type: 2}\n", "a" * 32)
    write("Player.prefab", "%YAML 1.1\nMesh: {fileID: 4300000, guid: " + "c" * 32 + ", type: 2}\n", "d" * 32)
    write("Wall.mat", "%YAML 1.1\nm_Name: Wall\n", "e" * 32)
    write("WallCopy.mat", "%YAML 1.1\nm_Name: WallCopy\n", "e" * 32)
    write("Door.prefab", "%YAML 1.1\n<<<<<<< HEAD\nm_Name: Door\n=======\nm_Name: Entry\n>>>>>>> branch\n", "f" * 32)
    write("Movement.cs", "public class Movement {}\n")
    write("Removed.asset.meta", "guid: " + "1" * 32 + "\n")
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4096, 1, 8, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(b"\0" * 4097)) + chunk(b"IEND", b"")
    write("EnvironmentAtlas.png", png, "2" * 32)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        create_demo(args.directory)
    except (OSError, ValueError) as error:
        parser.exit(2, str(error) + "\n")
    print(f"Demo created at {args.directory}")
