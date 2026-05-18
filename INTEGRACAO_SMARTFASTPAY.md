# Integração SmartFastPay — Como Funciona

Este documento explica de forma simples como a plataforma Smart Wallet se comunica com a SmartFastPay para processar depósitos (pay-in) e saques (pay-out).

---

## Visão Geral

A SmartFastPay é a empresa que processa os pagamentos. A nossa plataforma nunca toca diretamente no dinheiro — ela instrui a SmartFastPay a cobrar ou pagar, e a SmartFastPay nos avisa quando algo acontece.

A comunicação funciona em dois sentidos:

| Direção | Quem chama | O quê |
|---------|-----------|-------|
| **Nossa plataforma → SmartFastPay** | Backend (Flask) | Criar pagamento, criar saque |
| **SmartFastPay → Nossa plataforma** | SmartFastPay (webhook) | Avisar que o status mudou |

---

## Autenticação: OAuth2

Antes de qualquer chamada à API, o backend precisa de um token de acesso.

**Endpoint:**
```
POST https://sandbox.smartfastpay.com/oauth2/token
```

**Como funciona:**
1. O backend envia o `client_id` e `client_secret` codificados em Base64 no header `Authorization: Basic ...`
2. A SmartFastPay devolve um `access_token` com prazo de validade
3. Esse token é **cacheado em memória** e reutilizado em todas as chamadas seguintes, sendo renovado automaticamente antes de expirar

```
Header: Authorization: Basic base64(client_id:client_secret)
Body:   grant_type=client_credentials
```

Todas as chamadas à API usam o token obtido:
```
Header: Authorization: Bearer <access_token>
```

---

## Fluxo de Pay-in (Depósito)

O usuário quer depositar dinheiro na carteira. Como o sistema não coleta dados de cartão ou PIX diretamente, ele redireciona o usuário para uma página de checkout hospedada pela SmartFastPay.

### Passo a passo

```
Usuário clica em "Depositar"
        │
        ▼
[1] Frontend envia pedido ao nosso backend
        │   POST /api/payin/checkout
        │   { "currency": "BRL", "amount": 100.00 }
        │
        ▼
[2] Backend cria transação local no banco (status: pending)
        │
        ▼
[3] Backend chama a SmartFastPay
        │   POST /v2/transaction/checkout
        │   Envia: dados do cliente, valor, moeda, país,
        │          notification_url, redirect_url
        │
        ▼
[4] SmartFastPay devolve uma URL de checkout
        │   { "data": { "url": "https://sandbox-checkout.smartfastpay.com/...", "transaction_id": "..." } }
        │
        ▼
[5] Backend salva o external_id e retorna a URL ao frontend
        │
        ▼
[6] Frontend redireciona o usuário para a URL do checkout da SmartFastPay
        │
        ▼
[7] Usuário escolhe o método de pagamento (PIX, cartão, etc.) e paga
        │
        ▼
[8] SmartFastPay chama nosso webhook avisando o novo status
        │   POST /api/webhook/notification
        │
        ▼
[9] SmartFastPay redireciona o usuário de volta para:
        │   http://localhost/wallet?tx=<transaction_id>
        │
        ▼
[10] Frontend detecta o ?tx= na URL, sincroniza o status e mostra o resultado
```

### Campos enviados na criação do checkout

```json
{
  "customer": {
    "id": "<uuid do usuário>",
    "name": "João Silva",
    "email": "joao@email.com",
    "document": { "type": "CPF", "number": "12345678900" },
    "phone": "+5581912345678",
    "address": { ... }
  },
  "transaction": {
    "id": "<uuid local>",
    "currency": "BRL",
    "amount": 100.00
  },
  "country": "BRA",
  "notification_url": "https://xxxx.ngrok-free.app/api/webhook/notification",
  "redirect_url": "http://localhost/wallet?tx=<uuid local>"
}
```

> O `notification_url` precisa ser uma URL pública acessível pela internet. Em desenvolvimento local, usamos o **ngrok** para expor o backend.

---

## Fluxo de Pay-out (Saque)

O usuário quer sacar dinheiro da carteira para uma conta bancária, PIX ou carteira digital.

### Passo a passo

```
Usuário clica em "Sacar", preenche dados bancários
        │
        ▼
[1] Frontend envia pedido ao nosso backend
        │   POST /api/payout/
        │   { "currency": "BRL", "amount": 50.00,
        │     "payment_method": "pix",
        │     "method_data": { "transfer": { "value": "11912345678" } } }
        │
        ▼
[2] Backend verifica saldo suficiente na carteira
        │
        ▼
[3] Backend deduz o valor do saldo imediatamente (reserva)
        │
        ▼
[4] Backend cria transação local (status: pending, payment_method: pix)
        │
        ▼
[5] Backend chama a SmartFastPay
        │   POST /v2/payout
        │   Envia: dados do cliente, valor, método de pagamento,
        │          dados bancários, notification_url
        │
        ▼
[6] SmartFastPay confirma o recebimento (status ainda: pending)
        │
        ▼
[7] SmartFastPay processa o pagamento e chama nosso webhook
        │   POST /api/webhook/notification
        │   Status: paid | failed | cancelled
        │
        ▼
[8] Se falhou: backend estorna o valor de volta para a carteira
    Se passou: saldo permanece deduzido
```

### Métodos de saque disponíveis por país

| País | Métodos |
|------|---------|
| Brasil (BRL) | `pix`, `bank_transfer` |
| Colômbia (COP) | `transfiya`, `breb`, `bank_transfer` |
| Argentina (ARS) | `bank_transfer` |

---

## Webhook — Como o SmartFastPay nos avisa

O webhook é o mecanismo pelo qual a SmartFastPay nos notifica quando o status de uma transação muda. É uma chamada HTTP feita **do servidor deles para o nosso**.

**Endpoint no nosso backend:**
```
POST /api/webhook/notification
```

### Estrutura do payload recebido

```json
{
  "callback": true,
  "data": [
    {
      "id": "<external_id da transação>",
      "transaction_id": "<nosso uuid interno>",
      "status": "paid",
      "payment_status": "paid",
      "method": "pix",
      "amount": "100.00",
      "currency": "BRL"
    }
  ]
}
```

> O campo `data` é sempre um **array** — pegamos o primeiro elemento (`data[0]`).

### O que o backend faz ao receber o webhook

```
Recebe o payload
        │
        ▼
Extrai external_id (campo "id" ou "transaction_id")
        │
        ▼
Normaliza o status para nossos valores canônicos:
  "success"    → "paid"
  "authorized" → "paid"
  "denied"     → "failed"
  "canceled"   → "cancelled"
        │
        ▼
Busca a transação no banco pelo external_id
        │
        ▼
Atualiza o status e o método de pagamento (se ainda não registrado)
        │
        ▼
Se for pay-in e status = paid:
    → Credita o valor na carteira do usuário
Se for pay-out e status = failed/cancelled:
    → Estorna o valor na carteira do usuário
        │
        ▼
Retorna HTTP 200 {"message": "OK"}
```

---

## SmartFastPay-Signature — Verificação de Autenticidade

### O que é

Quando a SmartFastPay chama nosso webhook, ela pode incluir um header `SmartFastPay-Signature` com uma assinatura criptográfica do payload. Isso serve para garantir que a requisição veio realmente deles — e não de alguém tentando fraudar o sistema.

### Como funciona (teoria)

A assinatura é gerada com **HMAC-SHA256**:

```
signature = HMAC-SHA256(chave_secreta, corpo_da_requisição_em_bytes)
```

No nosso lado, repetiríamos o mesmo cálculo e compararíamos:

```python
import hmac, hashlib

def verificar_assinatura(payload_bytes: bytes, signature_recebida: str, chave_secreta: str) -> bool:
    esperada = hmac.new(
        chave_secreta.encode(),
        payload_bytes,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(esperada, signature_recebida)
```

> `hmac.compare_digest` é obrigatório (em vez de `==`) para evitar ataques de timing.

### Estado atual da implementação

⚠️ **A verificação de assinatura NÃO está implementada** na versão atual.

O webhook aceita qualquer requisição POST que chegue no endpoint correto. Isso é aceitável em **sandbox/desenvolvimento**, mas **deve ser implementado antes de ir para produção**.

Para implementar:
1. Obter a `webhook_secret` fornecida pela SmartFastPay no painel deles
2. Adicioná-la ao `.env` como `SFP_WEBHOOK_SECRET`
3. No início do handler `notification()`, verificar o header antes de processar:

```python
sig = request.headers.get("SmartFastPay-Signature", "")
body = request.get_data()  # bytes brutos, antes de parsear JSON
if not verificar_assinatura(body, sig, current_app.config["SFP_WEBHOOK_SECRET"]):
    return jsonify({"error": "Invalid signature"}), 401
```

---

## Sincronização de Status (Polling)

Como o webhook pode falhar ou chegar com atraso, o backend também consulta ativamente o status das transações.

**Endpoint da SmartFastPay:**
```
GET /v2/transaction/{external_id}
```

---

## Resumo dos Endpoints Utilizados

### SmartFastPay (chamadas que fazemos)

| Método | URL | Para quê |
|--------|-----|---------|
| `POST` | `/oauth2/token` | Obter token de acesso |
| `POST` | `/v2/transaction/checkout` | Criar sessão de checkout (pay-in) |
| `POST` | `/v2/payout` | Criar saque (pay-out) |
| `GET` | `/v2/transaction/{id}` | Consultar status de uma transação |

### Nossa API (chamadas que recebemos)

| Método | URL | De quem | Para quê |
|--------|-----|---------|---------|
| `POST` | `/api/payin/checkout` | Frontend | Iniciar depósito |
| `POST` | `/api/payout/` | Frontend | Solicitar saque |
| `POST` | `/api/webhook/notification` | SmartFastPay | Receber atualização de status |
| `POST` | `/api/wallet/transactions/{id}/sync` | Frontend | Sincronizar transação específica |

---

## Ambiente de Testes (Sandbox)

- **API:** `https://sandbox.smartfastpay.com`
- **Checkout:** `https://sandbox-checkout.smartfastpay.com`
- Os pagamentos no sandbox **não movem dinheiro real**
- Para receber webhooks localmente, é necessário expor o backend com **ngrok** (`./start.sh` faz isso automaticamente)
- A URL pública do ngrok muda a cada restart — o script `start.sh` atualiza o `.env` automaticamente
