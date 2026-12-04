# Desafio Final: Gerar Thumbnails com Cloud Functions Gen2

## Visao Geral

Este guia implanta uma Cloud Function Gen2 que reage a novos objetos em um bucket do Cloud Storage, gera uma miniatura de imagens PNG/JPG/JPEG com dimensões máximas de 64x64 pixels e publica o nome do objeto gerado em um tópico Pub/Sub.

Todos os recursos regionais são criados em `us-east5`. O projeto e suas VPCs existentes são preservados; este desafio não exige criar VMs, VPCs ou conectores de VPC. A função usa serviços gerenciados do Google Cloud para acessar Storage e Pub/Sub.

## Introdução

O fluxo é orientado a eventos: um upload no bucket de entrada aciona o Eventarc, que entrega o evento à função. A função ignora miniaturas já geradas, processa apenas imagens compatíveis, grava o resultado no mesmo bucket e publica o nome da miniatura no Pub/Sub.

O sufixo `_64x64_thumbnail` evita o processamento recursivo do objeto gerado. Os nomes de função, tópico e service account definidos no desafio foram preservados. O ID do projeto deve ser o projeto ativo do laboratório; não reutilize um ID de exemplo de outra sessão.

## Pré-requisitos e Variáveis

### Pré-requisitos

- Acesso ao projeto do desafio e ao Cloud Shell ou a um ambiente com `gcloud`, Node.js 22, npm e `curl`.
- Permissões para ativar APIs, criar buckets/tópicos/service accounts, conceder os papéis IAM abaixo e implantar Cloud Functions Gen2.
- A identidade que executa o deploy precisa poder usar a service account de runtime, normalmente por meio de `roles/iam.serviceAccountUser`.
- Os nomes de bucket precisam ser globalmente únicos. Se o nome escolhido já estiver ocupado, ajuste `BUCKET_INPUT` e `BUCKET_STAGE` antes de criar os recursos.

### Passo 1: Definir o contexto

Use o ID do projeto fornecido para a sessão atual do laboratório. Os buckets mantêm o padrão do desafio; ajuste-os conforme ambiente se os nomes não estiverem disponíveis.

```bash
export PROJECT_ID="qwiklabs-gcp-02-5fefdcf8c210"
export REGION="us-east5"
export ZONE="us-east5-a"
export TOPIC_NAME="topic-memories-492"
export FUNCTION_NAME="memories-thumbnail-generator"
export ENTRY_POINT="$FUNCTION_NAME"
export SA_NAME="cloudfunctionsa"
export SA_FUNCTION="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
export BUCKET_INPUT="${PROJECT_ID}-bucket"
export BUCKET_STAGE="${PROJECT_ID}-stage"
export SUBSCRIPTION_NAME="topic-memories-sub"

 gcloud config set project "$PROJECT_ID"
 gcloud config set compute/region "$REGION"
 gcloud config set compute/zone "$ZONE"
 export PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
```

**Explicação dos parâmetros:**

- `PROJECT_ID`: projeto ativo do laboratório, não um valor fixo de exemplo.
- `REGION` e `ZONE`: atendem ao padrão Jooli Inc.; bucket, função e trigger usam a região, enquanto a zona fica configurada para comandos de Compute caso sejam necessários.
- `SA_FUNCTION`: identidade usada pela função e pelo trigger Eventarc.
- `BUCKET_INPUT` e `BUCKET_STAGE`: nomes derivados do projeto para reduzir colisões; ajuste se já existirem.

### Passo 2: Conferir a conta e as ferramentas

```bash
gcloud auth list
node --version
npm --version
```

Use uma versão Node.js compatível com o runtime `nodejs22` do deploy.

---

## TAREFA 1: Ativar as APIs e preparar recursos

### Conceito

Cloud Functions Gen2 usa Cloud Build, Artifact Registry, Cloud Run e Eventarc. O bucket de entrada recebe imagens e o bucket de staging guarda artefatos temporários do deploy. O tópico Pub/Sub recebe os nomes das miniaturas.

### Passo 1: Ativar as APIs necessárias

```bash
gcloud services enable \
  cloudfunctions.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  run.googleapis.com \
  eventarc.googleapis.com \
  pubsub.googleapis.com \
  storage.googleapis.com
```

Aguarde a ativação terminar antes de continuar. O primeiro uso de alguns serviços também pode levar alguns minutos para provisionar as service agents.

### Passo 2: Criar os buckets e o tópico

```bash
gcloud storage buckets create "gs://${BUCKET_STAGE}" --location="$REGION"
gcloud storage buckets create "gs://${BUCKET_INPUT}" --location="$REGION"
gcloud pubsub topics create "$TOPIC_NAME" --project="$PROJECT_ID"
```

**Explicação dos parâmetros:**

- `--location="$REGION"`: cria buckets regionais em `us-east5`.
- `--project`: garante que o tópico seja criado no projeto selecionado.
- O trigger de Storage e a função precisam estar em regiões compatíveis; mantenha o bucket de entrada na mesma região da função.

**Resultado esperado:**

```text
Created bucket gs://...-stage
Created bucket gs://...-bucket
Created topic [projects/.../topics/topic-memories-492]
```

### Passo 3: Validar os recursos base

```bash
gcloud storage buckets describe "gs://${BUCKET_INPUT}" --format="yaml(name,location)"
gcloud storage buckets describe "gs://${BUCKET_STAGE}" --format="yaml(name,location)"
gcloud pubsub topics describe "$TOPIC_NAME" --project="$PROJECT_ID"
```

---

## TAREFA 2: Criar o código da função

### Conceito

O handler recebe um evento Cloud Storage, baixa a imagem, redimensiona-a com `sharp`, grava a miniatura no bucket de origem e envia o nome ao Pub/Sub. A função ignora extensões não suportadas e seus próprios objetos de saída.

### Passo 1: Criar o diretório e o handler

Execute no Cloud Shell:

```bash
mkdir -p "$FUNCTION_NAME"
cd "$FUNCTION_NAME"
```

Crie `index.js`:

```bash
cat > index.js <<'EOF'
const functions = require('@google-cloud/functions-framework');
const { Storage } = require('@google-cloud/storage');
const { PubSub } = require('@google-cloud/pubsub');
const sharp = require('sharp');
const path = require('node:path');

const storage = new Storage();
const pubsub = new PubSub();
const topicName = process.env.TOPIC_NAME;

functions.cloudEvent(process.env.ENTRY_POINT, async cloudEvent => {
  const { bucket: bucketName, name: fileName } = cloudEvent.data;
  const extension = path.extname(fileName).toLowerCase();
  const supportedExtensions = ['.png', '.jpg', '.jpeg'];

  if (path.basename(fileName).includes('_64x64_thumbnail')) {
    console.log(`Objeto já processado: gs://${bucketName}/${fileName}`);
    return;
  }

  if (!supportedExtensions.includes(extension)) {
    console.log(`Formato não suportado: gs://${bucketName}/${fileName}`);
    return;
  }

  const bucket = storage.bucket(bucketName);
  const thumbnailName = `${fileName.slice(0, -extension.length)}_64x64_thumbnail${extension}`;
  const [image] = await bucket.file(fileName).download();
  const outputFormat = extension === '.png' ? 'png' : 'jpeg';
  const thumbnail = await sharp(image)
    .resize(64, 64, { fit: 'inside', withoutEnlargement: true })
    .toFormat(outputFormat)
    .toBuffer();

  await bucket.file(thumbnailName).save(thumbnail, {
    metadata: {
      contentType: outputFormat === 'png' ? 'image/png' : 'image/jpeg',
    },
  });

  await pubsub.topic(topicName).publishMessage({
    data: Buffer.from(thumbnailName),
  });

  console.log(`Miniatura criada: gs://${bucketName}/${thumbnailName}`);
  console.log(`Nome publicado no tópico ${topicName}`);
});
EOF
```

`fit: 'inside'` mantém a proporção e limita cada dimensão a 64 pixels; imagens menores não são ampliadas. O handler relança falhas não tratadas, permitindo que a plataforma aplique a política de retry do evento.

### Passo 2: Criar o manifesto e instalar dependências

```bash
cat > package.json <<'EOF'
{
  "name": "memories-thumbnail-generator",
  "version": "1.0.0",
  "private": true,
  "main": "index.js",
  "engines": {
    "node": "22.x"
  }
}
EOF

npm install --save @google-cloud/functions-framework @google-cloud/storage @google-cloud/pubsub sharp
```

O `npm install` grava as dependências no manifesto e gera o lockfile utilizado no build.

### Passo 3: Verificar os arquivos locais

```bash
npm ls --depth=0
ls -l index.js package.json package-lock.json
```

---

## TAREFA 3: Criar a service account e aplicar IAM

### Conceito

A service account dedicada é usada no runtime e no trigger. Ela precisa ler a imagem original, gravar a miniatura, publicar no tópico e receber eventos do Eventarc. O agente de serviço do Cloud Storage também precisa publicar eventos para que o Eventarc os receba.

### Passo 1: Criar a service account

```bash
gcloud iam service-accounts create "$SA_NAME" \
  --project="$PROJECT_ID" \
  --display-name="Cloud Functions Runtime Service Account"
```

Se ela já existir no projeto, não a crie novamente; confira-a com:

```bash
gcloud iam service-accounts describe "$SA_FUNCTION" --project="$PROJECT_ID"
```

### Passo 2: Permitir leitura e gravação de objetos no bucket de entrada

```bash
gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_INPUT}" \
  --member="serviceAccount:${SA_FUNCTION}" \
  --role="roles/storage.objectAdmin"
```

O binding é aplicado somente ao bucket que contém as imagens e miniaturas.

### Passo 3: Permitir publicação no tópico

```bash
gcloud pubsub topics add-iam-policy-binding "$TOPIC_NAME" \
  --project="$PROJECT_ID" \
  --member="serviceAccount:${SA_FUNCTION}" \
  --role="roles/pubsub.publisher"
```

### Passo 4: Permitir que a service account receba eventos

```bash
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${SA_FUNCTION}" \
  --role="roles/eventarc.eventReceiver"
```

### Passo 5: Permitir que o agente do Cloud Storage publique eventos

```bash
gcloud storage service-agent --project="$PROJECT_ID"

gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:service-${PROJECT_NUMBER}@gs-project-accounts.iam.gserviceaccount.com" \
  --role="roles/pubsub.publisher"
```

O primeiro comando confirma/provisiona o service agent do Storage. O segundo concede a ele a permissão necessária para encaminhar eventos de bucket.

### Passo 6: Conferir os bindings

```bash
gcloud storage buckets get-iam-policy "gs://${BUCKET_INPUT}"
gcloud pubsub topics get-iam-policy "$TOPIC_NAME" --project="$PROJECT_ID"
gcloud projects get-iam-policy "$PROJECT_ID" \
  --flatten="bindings[].members" \
  --filter="bindings.members:${SA_FUNCTION}" \
  --format="table(bindings.role)"
```

---

## TAREFA 4: Implantar a Cloud Function Gen2

### Conceito

O deploy cria a função gerenciada no Cloud Run, configura o handler CloudEvent e registra um trigger de finalização de objeto para o bucket de entrada.

### Passo 1: Fazer o deploy

Execute a partir do diretório que contém `index.js` e `package.json`:

```bash
gcloud functions deploy "$FUNCTION_NAME" \
  --gen2 \
  --project="$PROJECT_ID" \
  --runtime=nodejs22 \
  --region="$REGION" \
  --source=. \
  --entry-point="$ENTRY_POINT" \
  --trigger-bucket="$BUCKET_INPUT" \
  --trigger-service-account="$SA_FUNCTION" \
  --stage-bucket="$BUCKET_STAGE" \
  --service-account="$SA_FUNCTION" \
  --set-env-vars="TOPIC_NAME=${TOPIC_NAME},ENTRY_POINT=${ENTRY_POINT}"
```

**Explicação dos parâmetros principais:**

- `--gen2`: implanta Cloud Functions de segunda geração.
- `--runtime=nodejs22`: seleciona o runtime compatível com o código.
- `--region`: coloca função e trigger em `us-east5`.
- `--entry-point`: nome do handler registrado pelo Functions Framework.
- `--trigger-bucket`: dispara a função quando um objeto é criado no bucket.
- `--trigger-service-account`: identidade usada pelo trigger Eventarc.
- `--stage-bucket`: bucket regional para staging do código-fonte.
- `--service-account`: identidade usada pelo código durante a execução.
- `--set-env-vars`: fornece o tópico e o nome do handler ao processo Node.js.

Não use `--allow-unauthenticated`: o acionamento é por evento do bucket, não por chamada HTTP pública.

**Resultado esperado:**

```text
Deploying function...
Creating function...
...done.
```

### Passo 2: Conferir a função e o trigger

```bash
gcloud functions describe "$FUNCTION_NAME" \
  --gen2 \
  --region="$REGION" \
  --project="$PROJECT_ID" \
  --format="yaml(name,state,buildConfig.runtime,serviceConfig.service,serviceConfig.serviceAccountEmail,eventTrigger)"

gcloud eventarc triggers list --location="$REGION" --project="$PROJECT_ID"
```

Se o trigger for criado, mas os eventos não invocarem a função, aplique a permissão de invocação à service account do trigger e repita o teste:

```bash
gcloud run services add-iam-policy-binding "$FUNCTION_NAME" \
  --region="$REGION" \
  --project="$PROJECT_ID" \
  --member="serviceAccount:${SA_FUNCTION}" \
  --role="roles/run.invoker"
```

---

## TAREFA 5: Testar o fluxo ponta a ponta

### Conceito

A assinatura Pub/Sub deve ser criada antes do upload; assinaturas novas não recebem mensagens publicadas anteriormente. O upload do arquivo de teste aciona a função, e a validação confere tanto o objeto gerado quanto a mensagem publicada.

### Passo 1: Criar uma assinatura de teste

```bash
gcloud pubsub subscriptions create "$SUBSCRIPTION_NAME" \
  --topic="$TOPIC_NAME" \
  --project="$PROJECT_ID"
```

### Passo 2: Fazer upload de uma imagem

```bash
curl -fL -o map.jpg https://storage.googleapis.com/cloud-training/gsp315/map.jpg
gcloud storage cp map.jpg "gs://${BUCKET_INPUT}/map.jpg"
```

### Passo 3: Validar a miniatura

```bash
gcloud storage ls "gs://${BUCKET_INPUT}/map_64x64_thumbnail.jpg"
```

O resultado esperado inclui o objeto `map_64x64_thumbnail.jpg`. A primeira execução pode levar alguns minutos enquanto o trigger é provisionado e o evento é processado.

### Passo 4: Validar a mensagem Pub/Sub

```bash
gcloud pubsub subscriptions pull "$SUBSCRIPTION_NAME" \
  --project="$PROJECT_ID" \
  --limit=1 \
  --auto-ack
```

A mensagem deve conter `map_64x64_thumbnail.jpg`. `--auto-ack` confirma a mensagem ao recebê-la e a remove da fila pendente da assinatura.

### Passo 5: Consultar os logs

```bash
gcloud functions logs read "$FUNCTION_NAME" \
  --gen2 \
  --region="$REGION" \
  --project="$PROJECT_ID" \
  --limit=50
```

Procure os registros `Miniatura criada` e `Nome publicado no tópico`.

---

## Validação Final

```bash
gcloud functions describe "$FUNCTION_NAME" --gen2 --region="$REGION" --project="$PROJECT_ID"
gcloud eventarc triggers list --location="$REGION" --project="$PROJECT_ID"
gcloud storage ls "gs://${BUCKET_INPUT}/"
gcloud pubsub subscriptions describe "$SUBSCRIPTION_NAME" --project="$PROJECT_ID"
```

Checklist:

- A função está implantada em `us-east5`.
- O trigger aponta para o bucket de entrada em `us-east5`.
- O upload de uma imagem compatível cria um objeto com sufixo `_64x64_thumbnail`.
- A assinatura recebe o nome da miniatura no tópico configurado.
- O upload da própria miniatura não inicia processamento recursivo.

## Troubleshooting

- **Erro de nome de bucket indisponível:** altere `BUCKET_INPUT` ou `BUCKET_STAGE` para nomes globalmente únicos e recrie as variáveis antes de criar os buckets.
- **Erro de permissão ao criar o trigger:** confira `roles/eventarc.eventReceiver` na service account do trigger e `roles/pubsub.publisher` no agente de serviço do Cloud Storage. Confirme também se as APIs terminaram de ativar.
- **A função não consegue acessar Storage ou Pub/Sub:** confira os bindings `roles/storage.objectAdmin` no bucket e `roles/pubsub.publisher` no tópico para `SA_FUNCTION`.
- **O deploy não consegue usar a service account:** a identidade que executa o deploy precisa de `roles/iam.serviceAccountUser` sobre `SA_FUNCTION`.
- **A assinatura não mostra mensagens:** crie a assinatura antes do próximo upload, confirme a publicação nos logs e envie novamente uma imagem suportada.
- **A miniatura não aparece:** confira os logs da função, o nome/extensão do objeto e a localização do bucket. Os formatos aceitos são PNG, JPG e JPEG.
- **A função registra erro de invocação:** confirme o binding `roles/run.invoker` para a identidade configurada em `--trigger-service-account`.

## Limpeza (Opcional)

Estes comandos removem os recursos criados pelo guia. Confirme os nomes antes de executar; a exclusão dos buckets apaga os objetos armazenados.

```bash
gcloud functions delete "$FUNCTION_NAME" --gen2 --region="$REGION" --project="$PROJECT_ID" --quiet
gcloud pubsub subscriptions delete "$SUBSCRIPTION_NAME" --project="$PROJECT_ID" --quiet
gcloud pubsub topics delete "$TOPIC_NAME" --project="$PROJECT_ID" --quiet
gcloud storage rm --recursive "gs://${BUCKET_INPUT}/**"
gcloud storage buckets delete "gs://${BUCKET_INPUT}" --quiet
gcloud storage rm --recursive "gs://${BUCKET_STAGE}/**"
gcloud storage buckets delete "gs://${BUCKET_STAGE}" --quiet
gcloud iam service-accounts delete "$SA_FUNCTION" --project="$PROJECT_ID" --quiet
```

Os bindings de projeto concedidos ao trigger e ao agente de serviço podem ser removidos após confirmar que nenhum outro recurso do projeto depende deles. Não remova papéis de service agents compartilhados sem verificar esse impacto.

## Conceitos-Chave

| Conceito             | Significado neste desafio                                                    |
| -------------------- | ---------------------------------------------------------------------------- |
| Cloud Functions Gen2 | Executa o handler Node.js em infraestrutura gerenciada baseada em Cloud Run. |
| Cloud Storage        | Recebe o arquivo original e armazena a miniatura.                            |
| Eventarc             | Encaminha o evento de criação do objeto para a função.                   |
| Pub/Sub              | Distribui o nome da miniatura para consumidores inscritos no tópico.        |
| Service account      | Identidade de runtime e do trigger, com permissões concedidas por IAM.      |
| Região              | `us-east5`, aplicada à função, ao trigger e aos buckets.                |

## Fluxo Final

```text
Upload para o bucket em us-east5
  -> Evento Cloud Storage
  -> Trigger Eventarc
  -> Cloud Function Gen2 em us-east5
  -> Miniatura *_64x64_thumbnail no bucket
  -> Nome da miniatura publicado no tópico Pub/Sub
```
