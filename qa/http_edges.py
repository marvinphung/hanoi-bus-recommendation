"""Kiểm tra biên HTTP và khôi phục sau khi máy khách ngắt."""
import http.client
import json
import socket
import time

from qa.run_acceptance import dump, request, server


def main():
    rows=[]
    with server() as (port,_,_):
        def run(name,operation,expected):
            start=time.perf_counter()
            try:
                actual=operation()
            except Exception as exc:
                actual=f'{type(exc).__name__}: {exc}'
            rows.append(dict(id=name,expected=expected,actual=actual,status='PASS' if actual==expected else 'FAIL',
                             ms=(time.perf_counter()-start)*1000))
        def raw(headers,body=b'',half_close=True):
            with socket.create_connection(('127.0.0.1',port),timeout=10) as conn:
                conn.sendall(b'POST /api/search HTTP/1.0\r\n'+headers+b'\r\n'+body)
                if half_close:
                    conn.shutdown(socket.SHUT_WR)
                return int(conn.makefile('rb').readline().split()[1])
        run('no-length',lambda:raw(b''),400)
        run('wrong-length-short-body',lambda:raw(b'Content-Length: 3\r\n',b'{}'),400)
        run('invalid-length',lambda:raw(b'Content-Length: abc\r\n'),400)
        run('read-timeout',lambda:raw(b'Content-Length: 3\r\n',b'{}',False),408)
        for path in ('/database/xe_buyt_ha_noi.sqlite3','/../README.md','/%2e%2e/README.md'):
            run(path,lambda:request(port,path)[0],404)
        run('unknown-post',lambda:request(port,'/api/unknown',{})[0],404)
        def method():
            conn=http.client.HTTPConnection('127.0.0.1',port,timeout=10)
            try:
                conn.request('PUT','/api/search')
                return conn.getresponse().status
            finally:
                conn.close()
        run('unsupported-method',method,501)
        p=dict(diem_di=[21.005,105.8436],diem_den=[20.980,105.842],gio='07:30')
        body=json.dumps(p).encode()
        def disconnect():
            with socket.create_connection(('127.0.0.1',port),timeout=10) as conn:
                conn.sendall(f'POST /api/search-stream HTTP/1.0\r\nContent-Length: {len(body)}\r\n\r\n'.encode()+body)
                return b'200' in conn.makefile('rb').readline()
        run('stream-client-disconnect',disconnect,True)
        run('search-after-disconnect',lambda:request(port,'/api/search',p)[0],200)
        run('health-after-invalid-requests',lambda:request(port,'/api/health')[0],200)
    dump('evidence/logs/http-edges.json',rows)
    print(f'{sum(r["status"]=="PASS" for r in rows)}/{len(rows)} PASS')
    return any(r['status']=='FAIL' for r in rows)


if __name__=='__main__':
    raise SystemExit(main())
