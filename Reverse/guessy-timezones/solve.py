import socket
import re
import ctypes

HOST = 'challs.glacierctf.com'
PORT = 13386


def recv_until(sock: socket.socket, marker: bytes, timeout: float = 10.0) -> bytes:
    sock.settimeout(timeout)
    data = b''
    while marker not in data:
        chunk = sock.recv(1)
        if not chunk:
            break
        data += chunk
    return data


def main():
    libc = ctypes.CDLL('libc.so.6')
    libc.srand.argtypes = [ctypes.c_uint]
    libc.rand.restype = ctypes.c_int

    with socket.create_connection((HOST, PORT)) as s:
        # Read initial banner up to prompt
        data = recv_until(s, b'> ')
        print(data.decode('utf-8', errors='ignore'))

        # Trigger time for a known timezone
        s.sendall(b'time\n')
        data = recv_until(s, b': ')
        print(data.decode('utf-8', errors='ignore'))

        s.sendall(b'Europe/Vienna\n')

        data = recv_until(s, b'> ')
        decoded = data.decode('utf-8', errors='ignore')
        print(decoded)

        m = re.search(r'THIS IS THE SEED: (\d+)', decoded)
        if not m:
            raise RuntimeError('Seed not found in output')
        seed = int(m.group(1))
        print('Seed:', seed)

        libc.srand(seed)
        winning = libc.rand()
        print('Computed winning number:', winning)

        # Send solve with computed number
        s.sendall(b'solve\n')
        data = recv_until(s, b': ')
        print(data.decode('utf-8', errors='ignore'))

        s.sendall(str(winning).encode() + b'\n')

        # Read rest (should include flag)
        # Read until connection closes
        chunks = []
        while True:
            try:
                chunk = s.recv(4096)
            except socket.timeout:
                break
            if not chunk:
                break
            chunks.append(chunk)
        final = b''.join(chunks)
        print(final.decode('utf-8', errors='ignore'))


if __name__ == '__main__':
    main()
