"""Synthetic minidumps test exception metadata, Crashpad annotations and privacy."""
import importlib.util
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('inspect_chrome_dumps', ROOT/'tools/inspect-chrome-minidumps.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fixture():
    data = bytearray(32 + 4 * 12)

    def add(blob):
        offset = len(data)
        data.extend(blob)
        return offset

    def string(text, encoding='utf-8'):
        value = text.encode(encoding)
        return add(struct.pack('<I', len(value)) + value)

    def dictionary(pairs):
        entries = [(string(key), string(value)) for key, value in pairs]
        return add(struct.pack('<I', len(entries)) + b''.join(struct.pack('<II', *e) for e in entries))

    safe = dictionary([('ver', '158.0.8127.88'), ('url', 'https://private.example/?secret=do-not-print')])
    key, value = string('ptype'), string('renderer')
    objects = add(struct.pack('<IIHHI', 1, key, 1, 0, value))
    module_info = add(struct.pack('<IIIIIII', 1, 0, 0, 0, 0, 16, objects))
    module_info_list = add(struct.pack('<IIII', 1, 0, 28, module_info))
    crashpad = struct.pack('<I', 1) + bytes(32) + struct.pack('<IIII', 20, safe, 16, module_info_list)
    system = struct.pack('<H', 9) + bytes(54)
    context = bytearray(256)
    struct.pack_into('<Q', context, 248, 0x1234)
    context_rva = add(context)
    exception = bytearray(168)
    struct.pack_into('<I', exception, 0, 42)
    struct.pack_into('<I', exception, 8, 11)
    struct.pack_into('<Q', exception, 24, 8)
    struct.pack_into('<II', exception, 160, 256, context_rva)
    module_name = string('/opt/google/chrome/chrome', 'utf-16-le')
    module = bytearray(108)
    struct.pack_into('<QI', module, 0, 0x1000, 0x1000)
    struct.pack_into('<I', module, 20, module_name)
    streams = [(6, exception), (7, system), (4, struct.pack('<I', 1) + module), (0x43500001, crashpad)]
    for index, (kind, blob) in enumerate(streams):
        rva = add(blob)
        struct.pack_into('<III', data, 32 + index * 12, kind, len(blob), rva)
    struct.pack_into('<4sIIIIIQ', data, 0, b'MDMP', 0xa793, 4, 32, 0, 1796067334, 0)
    data.extend(b'raw-memory-password-do-not-print')
    return bytes(data)


class MinidumpTests(unittest.TestCase):
    def test_exception_module_and_allowlisted_annotations(self):
        report = m.Dump(fixture()).summary()
        self.assertEqual(report['exception_code'], '0xb')
        self.assertEqual(report['thread_id'], 42)
        self.assertEqual(report['exception_address'], '0x8')
        self.assertEqual(report['instruction_pointer'], '0x1234')
        self.assertEqual(report['instruction_module'], 'chrome')
        self.assertEqual(report['module_offset'], '0x234')
        self.assertEqual(report['annotations'], {'ver': '158.0.8127.88', 'ptype': 'renderer'})
        output = str(report)
        for private in ['private.example', 'secret=', 'raw-memory-password', '/opt/google']:
            self.assertNotIn(private, output)

    def test_rejects_truncated_or_corrupt_streams(self):
        for blob in (b'', b'wrong-signature', fixture()[:60]):
            with self.subTest(size=len(blob)), self.assertRaises(ValueError):
                m.Dump(blob)
        blob = bytearray(fixture())
        struct.pack_into('<I', blob, 8, 1000000)
        with self.assertRaises(ValueError):
            m.Dump(blob)

    def test_no_crashpad_stream_is_not_an_extension_verdict(self):
        blob = bytearray(fixture())
        struct.pack_into('<I', blob, 32 + 3 * 12, 0)
        report = m.Dump(blob).summary()
        self.assertEqual(report['annotations'], {})
        self.assertNotIn('cause', report)


if __name__ == '__main__':
    unittest.main()
