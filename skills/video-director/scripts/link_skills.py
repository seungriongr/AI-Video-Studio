#!/usr/bin/env python3
"""Link the two portable skills; preserve pre-existing folders and unrelated links."""
import argparse
from pathlib import Path


def link_skills(repo, target):
    repo, target = Path(repo).resolve(), Path(target).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    result = []
    for name in ('video-director', 'video-voiceover'):
        source, destination = repo / 'skills' / name, target / name
        if not (source / 'SKILL.md').is_file():
            raise ValueError('missing source skill: ' + name)
        if destination.is_symlink() and destination.resolve() == source.resolve():
            result.append((name, 'already linked'))
        elif destination.exists() or destination.is_symlink():
            result.append((name, 'kept existing destination'))
        else:
            destination.symlink_to(source, target_is_directory=True)
            result.append((name, 'linked'))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', type=Path)
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    for name, status in link_skills(args.repo, args.target):
        print(f'{name}: {status}')
