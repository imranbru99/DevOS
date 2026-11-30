#!/usr/bin/env python3
"""Read-only, allowlisted Chrome crash metadata; never uploads dump contents.

Formats: Chromium Breakpad minidump_format.h and Crashpad minidump_extensions.h.
This is metadata extraction, not a symbolized stack trace or a root-cause verdict.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import struct

LIMIT = 32 * 1024 * 1024
SAFE_KEYS = {'ptype', 'process_type', 'prod', 'ver', 'channel', 'plat'}


class Dump:
    def __init__(self, data):
        self.data = data
        if len(data) > LIMIT or self.read(0, 4) != b'MDMP':
            raise ValueError('unsupported minidump')
        self.streams = {}
        count, directory = self.unpack('<II', 8)
        if count > 4096:
            raise ValueError('too many streams')
        for index in range(count):
            kind, size, rva = self.unpack('<III', directory + index * 12)
            self.read(rva, size)
            self.streams[kind] = (rva, size)

    def read(self, offset, size):
        if offset < 0 or size < 0 or offset + size > len(self.data):
            raise ValueError('truncated or invalid minidump offset')
        return self.data[offset:offset + size]

    def unpack(self, fmt, offset):
        return struct.unpack(fmt, self.read(offset, struct.calcsize(fmt)))

    def string(self, rva, encoding='utf-8'):
        size, = self.unpack('<I', rva)
        if size > 8192:
            raise ValueError('annotation too long')
        return self.read(rva + 4, size).decode(encoding, errors='replace').rstrip('\0')

    def descriptor(self, offset):
        size, rva = self.unpack('<II', offset)
        self.read(rva, size)
        return rva if size else 0

    def annotations(self):
        result = {}

        def add(key, value):
            # No arbitrary crash keys, free-form error text, URLs or memory strings.
            if key in SAFE_KEYS and re.fullmatch(r'[A-Za-z0-9 ._-]{1,80}', value):
                result[key] = value

        def dictionary(rva):
            if not rva:
                return
            count, = self.unpack('<I', rva)
            if count > 4096:
                raise ValueError('too many annotations')
            for index in range(count):
                key, value = self.unpack('<II', rva + 4 + index * 8)
                name = self.string(key)
                if name in SAFE_KEYS:
                    add(name, self.string(value))

        crashpad, size = self.streams.get(0x43500001, (0, 0))
        if not crashpad or size < 52 or self.unpack('<I', crashpad)[0] < 1:
            return result
        dictionary(self.descriptor(crashpad + 36))
        modules = self.descriptor(crashpad + 44)
        if modules:
            count, = self.unpack('<I', modules)
            if count > 4096:
                raise ValueError('too many annotated modules')
            for index in range(count):
                link = modules + 4 + index * 12
                info = self.descriptor(link + 4)
                if not info or self.unpack('<I', info)[0] < 1:
                    continue
                dictionary(self.descriptor(info + 12))
                objects = self.descriptor(info + 20)
                if not objects:
                    continue
                length, = self.unpack('<I', objects)
                if length > 4096:
                    raise ValueError('too many annotation objects')
                for item in range(length):
                    key, kind, _, value = self.unpack('<IHHI', objects + 4 + item * 12)
                    name = self.string(key)
                    if kind == 1 and name in SAFE_KEYS:
                        add(name, self.string(value))
        return result

    def summary(self):
        stamp, = self.unpack('<I', 20)
        out = {'time_utc': dt.datetime.fromtimestamp(stamp, dt.timezone.utc).isoformat(),
               'annotations': self.annotations()}
        exception, size = self.streams.get(6, (0, 0))
        if size < 168:
            return out
        tid, = self.unpack('<I', exception)
        code, = self.unpack('<I', exception + 8)
        address, = self.unpack('<Q', exception + 24)
        out.update(thread_id=tid, exception_code=hex(code), exception_address=hex(address))
        system, system_size = self.streams.get(7, (0, 0))
        context_size, context = self.unpack('<II', exception + 160)
        # Windows AMD64 CONTEXT layout is also used by Linux x86_64 minidumps.
        ip = None
        if system_size >= 2 and self.unpack('<H', system)[0] == 9 and context_size >= 256:
            self.read(context, context_size)
            ip, = self.unpack('<Q', context + 248)
            out['instruction_pointer'] = hex(ip)
        modules, module_size = self.streams.get(4, (0, 0))
        if ip is not None and module_size >= 4:
            count, = self.unpack('<I', modules)
            if count > 4096 or 4 + count * 108 > module_size:
                raise ValueError('invalid module list')
            for index in range(count):
                entry = modules + 4 + index * 108
                base, length = self.unpack('<QI', entry)
                if base <= ip < base + length:
                    name, = self.unpack('<I', entry + 20)
                    basename = self.string(name, 'utf-16-le').replace('\\', '/').rsplit('/', 1)[-1]
                    if re.fullmatch(r'[A-Za-z0-9._+-]{1,100}', basename):
                        out['instruction_module'] = basename
                    out['module_offset'] = hex(ip - base)
                    break
        return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='*', type=Path)
    args = parser.parse_args()
    files = args.files
    if not files:
        root = Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config'))) / 'google-chrome/Crash Reports'
        files = sorted((p for folder in ('completed', 'pending') for p in (root/folder).glob('*.dmp')),
                       key=lambda p: p.stat().st_mtime, reverse=True)[:5]
    reports = []
    for path in files[:10]:
        try:
            with path.open('rb') as handle:
                report = Dump(handle.read(LIMIT + 1)).summary()
            reports.append({'dump': path.name, **report})
        except (OSError, ValueError, struct.error, OverflowError) as error:
            reports.append({'dump': path.name, 'error': type(error).__name__})
    print(json.dumps({'crashes': reports, 'note': 'Metadata only; no raw memory, URLs, command lines or uploads.'}, indent=2))


if __name__ == '__main__':
    main()
