"""Bounded by dockdiag's worker process. Raw reads; writes only to a new temporary file."""
import ctypes as c
import os
import time
import uuid
from . import bench, winapi


def volume_id(root):
    if not winapi.IS_WINDOWS:
        return None
    buf = c.create_unicode_buffer(1024)
    return buf.value if c.windll.kernel32.GetVolumeNameForVolumeMountPointW(str(root), buf, len(buf)) else None


def run(target, mb=64, write=False):
    root = target['root']
    if not target.get('volume_id') or volume_id(root) != target['volume_id']:
        raise ValueError('La unidad cambió: vuelve a identificar los discos.')
    k = bench._k
    k.SetFilePointerEx.argtypes = [c.c_void_p, c.c_longlong, c.c_void_p, c.c_uint]
    k.DeviceIoControl.argtypes = [c.c_void_p, c.c_uint, c.c_void_p, c.c_uint,
                                 c.c_void_p, c.c_uint, c.POINTER(c.c_uint), c.c_void_p]
    total = max(16, min(1024, int(mb))) * 1024 * 1024
    block = 1024 * 1024
    h = None
    buf = k.VirtualAlloc(None, block, 0x3000, 4)
    if not buf:
        raise MemoryError('No se pudo reservar el buffer alineado')
    result = {'root': root, 'identity': target.get('identity'), 'volume_id': target['volume_id'], 'mode': 'write_read' if write else 'read',
              'phases': {}, 'error': None, 'verified': False}
    try:
        if write:
            import shutil
            if shutil.disk_usage(root).free < total + 1024**3:
                raise ValueError('Espacio insuficiente: se requiere 1 GiB de margen.')
            path = os.path.join(root, 'SpaceSweep-dock-' + uuid.uuid4().hex + '.tmp')
            # CREATE_NEW, DELETE_ON_CLOSE: never overwrite an existing file, cleanup even on worker termination.
            h = k.CreateFileW(path, 0xC0000000, 0, None, 1, 0xA4000000, None)
            data = os.urandom(block)
            c.memmove(buf, data, block)
        else:
            # Resolve the CURRENT disk number from the already verified volume, never trust an old number.
            v = k.CreateFileW('\\\\.\\' + root[:2], 0, 3, None, 3, 0, None)
            if v in (None, bench.INVALID):
                raise OSError(c.get_last_error(), 'No se pudo abrir el volumen')
            try:
                out = (c.c_uint * 3)(); ret = c.c_uint()
                if not k.DeviceIoControl(v, 0x2D1080, None, 0, out, 12, c.byref(ret), None):
                    raise OSError(c.get_last_error(), 'No se pudo resolver el disco físico')
                number = out[1]
            finally:
                k.CloseHandle(v)
            h = k.CreateFileW('\\\\.\\PhysicalDrive' + str(number), 0x80000000, 3, None, 3, 0x20000000, None)
        if h in (None, bench.INVALID):
            raise OSError(c.get_last_error(), 'No se pudo abrir la unidad; requiere administrador')
        phases = ['write', 'read'] if write else ['read']
        for phase in phases:
            started = time.time(); tick = time.perf_counter(); done_bytes = 0; peak = 0
            if not k.SetFilePointerEx(h, 0 if write else 16 * 1024**2, None, 0):
                raise OSError(c.get_last_error(), 'Seek failed')
            for n in range(total // block):
                if time.perf_counter() - tick > 45:
                    raise TimeoutError('La fase superó 45 segundos; se detuvo la prueba.')
                if not write and n in (total // block // 3, 2 * (total // block // 3)):
                    fraction = .5 if n == total // block // 3 else .9
                    offset = int(target['size'] * fraction) // 4096 * 4096
                    if not k.SetFilePointerEx(h, offset, None, 0):
                        raise OSError(c.get_last_error(), 'Seek failed')
                done = c.c_uint(); t = time.perf_counter()
                fn = k.WriteFile if phase == 'write' else k.ReadFile
                if not fn(h, buf, block, c.byref(done), None) or done.value != block:
                    raise OSError(c.get_last_error(), phase + ': transferencia incompleta')
                peak = max(peak, block / 1e6 / max(time.perf_counter() - t, .000001))
                if write and phase == 'read' and c.string_at(buf, block) != data:
                    raise OSError('Verificación fallida: la lectura no coincide con lo escrito.')
                done_bytes += done.value
            elapsed = time.perf_counter() - tick
            result['phases'][phase] = {'bytes': done_bytes, 'seconds': elapsed, 'start': started,
                                       'end': time.time(), 'mbs': round(done_bytes / 1e6 / elapsed, 1),
                                       'peak_mbs': round(peak, 1)}
        result['verified'] = bool(write)
    except Exception as exc:
        result['error'] = str(exc)
    finally:
        if h not in (None, bench.INVALID):
            k.CloseHandle(h)
        k.VirtualFree(buf, 0, 0x8000)
    return result
