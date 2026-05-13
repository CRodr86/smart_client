## Desafio Técnico: Integração Smartfastpay (Merchant Simulation)

**Contexto:**
Para atuar no nosso suporte técnico de integração, você precisa vivenciar a jornada completa de um merchant. Seu objetivo é construir uma aplicação que se integre à nossa API para processar pagamentos (Pay-in) e saques (Pay-out) em diversos mercados da América Latina.

### 1. Escopo do Desenvolvimento
Sua aplicação deve ser capaz de realizar integrações para os seguintes países: **Argentina, Brasil, Colômbia**.

**Requisitos Técnicos:**
* **Autenticação:** Implementar o fluxo de autenticação utilizando o `CLIENT_ID` e `CLIENT_SECRET` fornecidos no `.env`.
* **Fluxo de Pay-in:** Criar uma transação de entrada para cada país listado acima.
* **Fluxo de Pay-out:** Criar uma solicitação de saída para cada país listado acima.
* **Webhook / Callback:** Sua aplicação deve possuir um endpoint público (você pode usar ferramentas como Ngrok ou serviços de deploy rápido, o que for mais prático e grátis) para receber as notificações de alteração de status enviadas pela Smartfastpay.

### 2. Fluxo Operacional (Passo a Passo)
1.  **Integração:** Utilize nossa documentação oficial: [https://docs.smartfastpay.com/](https://docs.smartfastpay.com/).
2.  **Criação:** Gere as transações via API.
3.  **Gestão no Backoffice:** Uma vez registrada uma operação que depende de aprovação manual eu acessarei o painel da Smartfastpay com as credenciais e forçarei manualmente a alteração de status (ex: de *Pending* para *Paid* ou *Cancelled*).
4.  **Conciliação:** Depois que eu execute a alteração manual de status, **confirme se o seu sistema recebeu o callback corretamente e atualizou o status no seu banco de dados local**.

### 3. Plataforma cliente
A aplicação que vai interagir com a Smartfastpay deve ter as seguintes características:
1. Deve contar com um endpoint para registrar usuários, a senha deve ser ser encriptada (JWT, por ejemplo).
2. Devemos guardar a seguinte informação do usuario (todos obrigatórios, com exceção com de address_2):
    * id: deve ser gerado um hash único de forma aleatória, seguindo o padrão "81401e09-a227-46ac-8890-03eb225a920a"
    * name: string
    * email: string, único
    * country: string (ARG, BRA ou COL)
    * phone: string (+CC NNNNNNNNNNN), CC é country code, o número (NNN...N) pode conter até 15 caracteres no total, excluir os 0 no começo do número, se o cliente digita 000123456789, deve-se considerar 123456789 ([https://www.twilio.com/docs/glossary/what-e164])
    * address_1: string
    * address_2: string
    * number: string (pode haver números tipo 101A ou 203 Bis...)
    * neighborhood: string
    * city: string
    * state: string
    * postal_code: string
    * country_code: string (ARG, BRA ou COL)
    * document_type: string
    * document_number: string único
        - Deve-se indicar o tipo de documento e o número do documento. Passo abaixo os documentos válidos, segundo o país, para os 3 países que devem estar disponíveis na plataforma:
            ```json
            {
                "id": 1,
                "abbreviation": "CPF",
                "name": "Cadastro de Pessoa Física",
                "country": "BRA",
                "regex_validation": null
            },
            {
                "id": 3,
                "abbreviation": "Passaporte",
                "name": "Passaporte",
                "country": "BRA",
                "regex_validation": null
            },
                    {
                "id": 4,
                "abbreviation": "CC",
                "name": "Cedula Ciudadania",
                "country": "COL",
                "regex_validation": "/^\\d+$/"
            },
            {
                "id": 5,
                "abbreviation": "CE",
                "name": "Cedula Extranjeria",
                "country": "COL",
                "regex_validation": "/^\\d{1,10}$/"
            },
            {
                "id": 7,
                "abbreviation": "NIT",
                "name": "Numero Identificacion Tributaria",
                "country": "COL",
                "regex_validation": "/^\\d{10}$/"
            },
            {
                "id": 8,
                "abbreviation": "PA",
                "name": "Pasaporte",
                "country": "COL",
                "regex_validation": null
            },
            {
                "id": 36,
                "abbreviation": "DNI",
                "name": "DNI",
                "country": "ARG",
                "regex_validation": null
            },
            {
                "id": 37,
                "abbreviation": "PASS",
                "name": "Passaporte",
                "country": "ARG",
                "regex_validation": null
            },
            {
                "id": 38,
                "abbreviation": "CUIT",
                "name": "Clave Única de Identificación Tributaria",
                "country": "ARG",
                "regex_validation": null
            }

            ```

        Exemplo de informação completa de um cliente:
        ```json
        "customer": {
            "id": "b48a0728-9ff4-47ee-8f1b-92d2d5813dda",
            "name": "John Doe",
            "email": "john.doe@teste.com",
            "document": {
                "type": "CPF",
                "number": "12345678909"
            },
            "phone": "+5511912345678",
            "address": {
                "address_1": "Rua da avenida",
                "address_2": "Quadra 01",
                "number": "100",
                "neighborhood": "Londrina",
                "city": "Florianópolis",
                "state": "SC",
                "postal_code": "12332-343",
                "country_code": "BRA"
            }
        }
        ```
3. A plataforma deve estar disponível em português e espanhol, de acordo com o país do cliente o idioma deve ser um ou outro, porém o cliente deve ter também a opção de escolher.
4. Para acessar o usuário deve primeiro registrar-se.
5. Uma vez registrado o usuário deve acessar com email e senha.
6. A plataforma é uma "carteira virtual" onde o usuário pode ter Reais, Pesos Argentinos ou Pesos Colombianos.
7. Inicialmente o usuário tem a carteira vazia.
8. Para guardar dinheiro na carteira virtual o usuário deve escolher uma das moedas e logo um método de pagamento (Pay-in) disponível no país daquela moeda e executar o pagamento, para isso vamos usar Smartfastpay. Se a transação é executada corretamente o dinheiro deverá aparecer na carteira do usuário. Caso o estado da transação seja modificado de forma manual no backoffice da Smartfastplay a nossa plataforma cliente deve reconhecer o novo estado da transação, no caso de que o estado da transação seja Paid o dinheiro deve aparecer na carteira virtual, se der errado temos que informar que a operação não se executou corretamente.
9. Para retirar o dinheiro da carteira o usuário deve escolher o valor que deseja (o limite da operação é o saldo que ele tem disponível na moeda que ele deseja sacar). Nesse caso devemos usar o fluxo de Pay-out da Smartfastpay. Se der certo, ele recebe uma confirmação e dinheiro o saldo da sua carteira, na moeda escolhida, diminui, se der errado temos que informar que a operação não se executou corretamente.
10. Os dados do usuário, os valores que tem em sua carteira (por cada moeda) e o histórico de transações realizadas devem ser guardados no banco de dados.
11. Uma transação dever ter um id aleatório, único, no seguinte formato: "b08e3897-6505-4bb4-81a5-6e3a1d29e277".
12. Frontend básico e minimalista. Se trata de um teste, aqui importam mais a funcionalidades.
13. Usar a página de checkout disponibilizada por Smartfastpay ([https://docs.smartfastpay.com/thesmartway/checkout-experience/overview])
14. Código documentado e seguindo boas práticas (comentários e nome de funções, variáveis e etc. em inglês).
15. Usar github para controle de versões, executando commits para cada novo incremento realizado na plataforma. O repositório remoto é git@github.com:CRodr86/smart_client.git.
16. Não trabalhar diretamente no branch Main, só passar o código a main quando tudo estiver funcional.
17. Empaquetar com docker.
18. Criar ambiente virtual de python para o back-end.
19. Para melhor organização, crie uma pasta chamada backend para o back-end e uma página chamada frontend para o front-end.

### 4 Recebimentos (Pay-out)
Como mencionado anteriormente os pagamentos serão feitos pelos através da página de checkout oferecidas pela Smartfastpay, porém para os recebimentos (saque) precisamos configurar cada método disponível para cada um dos três países (Argentina, Brasil e Colômbia). Abaixo envio os links das páginas da documentação que explicam como implementar o fluxo de recebimento:
* **Overview:** ([https://docs.smartfastpay.com/methods-and-markets/payout/overview])
* **PIX (Brasil):** ([https://docs.smartfastpay.com/methods-and-markets/payout/latam/brazil/pix])
* **Tranferência Bancária (Brasil):** ([https://docs.smartfastpay.com/methods-and-markets/payout/latam/brazil/bank-transfer])
* **Transfiya (Colômbia):** ([https://docs.smartfastpay.com/methods-and-markets/payout/latam/colombia/transfiya])
* **Bre-b (Colômbia):** ([https://docs.smartfastpay.com/methods-and-markets/payout/latam/colombia/bre-b])
* **Transferência Bancária (Colômbia):** ([https://docs.smartfastpay.com/methods-and-markets/payout/latam/colombia/bank-transfer])
* **Transferência Bancária (Argentina):** ([https://docs.smartfastpay.com/methods-and-markets/payout/latam/argentina/bank-transfer])

### 5. Entrega
* **Backend:** Flask + SQLAlchemy
* **Frontend:** React (Vite)
* **Banco de dados:** PostgreSQL
* **Empacotamento:** Docker