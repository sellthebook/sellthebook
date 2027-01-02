"""로컬 시험용 토스페이먼츠 모의 서버 (실서버와 무관).
.dev.vars 에 TOSS_API_MOCK=http://127.0.0.1:8799/v1/payments 를 두면 worker가 승인·취소·조회를 이 서버로 보낸다.
paymentKey가 'vbank'로 시작하면 가상계좌(입금 대기), 'fail'로 시작하면 승인 실패로 답한다."""
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime, timezone, timedelta

PAY = {}
KST = timezone(timedelta(hours=9))


def now():
    return datetime.now(KST).isoformat(timespec='seconds')


LIMIT = {'cancel': None}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('content-type', 'application/json')
        self.send_header('content-length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def body(self):
        n = int(self.headers.get('content-length') or 0)
        return json.loads(self.rfile.read(n) or b'{}')

    def do_POST(self):
        p = self.path.split('/v1/payments', 1)[-1]
        b = self.body()
        if p == '/confirm':
            k, oid, amt = b['paymentKey'], b['orderId'], int(b['amount'])
            if k.startswith('fail'):
                return self.send(400, {'code': 'REJECT_CARD_COMPANY', 'message': '카드사에서 거절했습니다(모의).'})
            t = {'paymentKey': k, 'orderId': oid, 'totalAmount': amt, 'balanceAmount': amt, 'approvedAt': now(),
                 'receipt': {'url': 'https://dashboard.tosspayments.com/receipt/mock-' + oid}}
            if k.startswith('vbank'):
                t.update(status='WAITING_FOR_DEPOSIT', method='가상계좌', approvedAt=None,
                         virtualAccount={'bankCode': '88', 'accountNumber': '56211100000000', 'customerName': '시험',
                                         'dueDate': (datetime.now(KST) + timedelta(days=3)).isoformat(timespec='seconds')})
            else:
                t.update(status='DONE', method='카드')
            PAY[oid] = t
            return self.send(200, t)
        if p.endswith('/cancel'):
            k = p.split('/')[1]
            t = next((x for x in PAY.values() if x['paymentKey'] == k), None)
            if not t:
                return self.send(404, {'code': 'NOT_FOUND_PAYMENT', 'message': '결제를 찾지 못했습니다(모의).'})
            amt = int(b.get('cancelAmount') or t['balanceAmount'])
            if LIMIT.get('cancel') is not None and amt > LIMIT['cancel']:
                return self.send(403, {'code': 'EXCEED_CANCEL_LIMIT', 'message': '취소 한도 금액을 초과하였습니다.'})
            if amt > t['balanceAmount']:
                return self.send(400, {'code': 'NOT_CANCELABLE_AMOUNT', 'message': '취소 금액이 남은 금액보다 큽니다(모의).'})
            t['balanceAmount'] -= amt
            t['status'] = 'CANCELED' if t['balanceAmount'] == 0 else 'PARTIAL_CANCELED'
            t.setdefault('cancels', []).append({'cancelAmount': amt, 'cancelReason': b.get('cancelReason', ''), 'canceledAt': now()})
            return self.send(200, t)
        if p == '/_limit':  # 시험용: 취소 한도 설정(없애려면 null)
            LIMIT['cancel'] = b.get('cancel')
            return self.send(200, LIMIT)
        if p == '/_cancel_outside':  # 시험용: 사이트를 거치지 않고 토스 쪽에서 취소된 경우(상점관리자·카드사 등)
            t = PAY[b['orderId']]
            t.setdefault('cancels', []).append({'cancelAmount': t['balanceAmount'], 'cancelReason': b.get('reason', '고객 요청'), 'canceledAt': now()})
            t.update(balanceAmount=0, status='CANCELED')
            return self.send(200, t)
        if p == '/_deposit':  # 시험용: 가상계좌 입금 처리
            t = PAY[b['orderId']]
            t.update(status='DONE', approvedAt=now())
            return self.send(200, t)
        self.send(404, {'code': 'NOT_FOUND', 'message': p})

    def do_GET(self):
        p = self.path.split('/v1/payments', 1)[-1]
        if p.startswith('/orders/'):
            oid = p.split('/')[2]
            if oid in PAY:
                return self.send(200, PAY[oid])
            return self.send(404, {'code': 'NOT_FOUND_PAYMENT', 'message': '없음(모의)'})
        self.send(404, {'code': 'NOT_FOUND'})


if __name__ == '__main__':
    HTTPServer(('127.0.0.1', int(sys.argv[1]) if len(sys.argv) > 1 else 8799), H).serve_forever()
