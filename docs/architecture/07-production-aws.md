# Production — Architecture cible sur AWS

> Statut : **historique**. Cette première production (Lambda d'agent, LangFuse) a été retirée (ADR-0089) ; ce qui tourne aujourd'hui est décrit dans [10 — AgentCore en service](10-agentcore-en-service.md).

Statut d'origine : cible des phases P0 à P7 de la [feuille de route](../roadmap-production.md), construite puis remplacée.
ADR : [0021](../adr/0021-objectif-de-production-demo-publique-budget-inferieur-a-30-p.md) à [0034](../adr/0034-abstraction-du-fournisseur-de-modeles-ollama-ou-bedrock.md)

## Vue d'ensemble des composants

```mermaid
flowchart LR
    V(["Visiteur"]) -- HTTPS --> CF["Amazon CloudFront<br/>+ AWS WAF<br/>(limitation par IP, règles managées)"]

    subgraph Edge["Couche edge"]
        CF
        S3W[("S3 privé<br/>page statique")]
    end

    subgraph App["Couche app — eu-west-3"]
        URL["Lambda Function URL<br/>auth IAM"]
        FN["AWS Lambda (image conteneur)<br/>agent LangGraph<br/>plafond d'exécutions simultanées"]
    end

    subgraph Data["Couche data — eu-west-3"]
        VEC[("Amazon S3 Vectors<br/>146 articles + métadonnées")]
        SSM[("SSM Parameter Store<br/>SecureString (KMS)")]
    end

    subgraph AI["Amazon Bedrock"]
        GEN["Claude<br/>profil d'inférence UE"]
        EMB["Embeddings multilingues"]
    end

    CF -- "/* (OAC)" --> S3W
    CF -- "/api/* (OAC, SigV4)" --> URL --> FN
    FN --> VEC
    FN --> GEN
    FN --> EMB
    FN --> SSM
    FN -- traces --> LF[("LangFuse Cloud (UE)")]

    subgraph Obs["Couche observability"]
        CW["CloudWatch<br/>journaux · métriques · alarmes"]
        BUD["AWS Budgets"]
        SNS["SNS → e-mail"]
    end
    FN -. journaux .-> CW
    CW --> SNS
    BUD --> SNS
```

## Déroulé d'une question

```mermaid
sequenceDiagram
    autonumber
    participant B as Navigateur
    participant CF as CloudFront + WAF
    participant L as Lambda (agent)
    participant V as S3 Vectors
    participant BR as Bedrock
    participant LF as LangFuse
    B->>CF: POST /api/ask {question} + x-amz-content-sha256
    CF->>CF: WAF : limite par IP, règles managées
    CF->>L: requête signée (OAC / SigV4)
    L->>L: limites applicatives (longueur, outils, tokens)
    L->>BR: embedding de la question
    L->>V: recherche (ou filtre article = N)
    V-->>L: chunks + métadonnées
    L->>BR: génération (Claude)
    BR-->>L: réponse sourcée
    L-->>LF: trace (asynchrone)
    L-->>CF: réponse (streaming possible)
    CF-->>B: réponse + sources
```

## Défense en profondeur (ADR-0026)

```mermaid
flowchart TD
    A["1. WAF : N requêtes / IP / 5 min sur /api/*, règles managées"] --> B["2. Origine verrouillée : Function URL appelable seulement par CloudFront (OAC)"]
    B --> C["3. Plafond d'exécutions simultanées de la Lambda : borne la dépense Bedrock"]
    C --> D["4. Limites dans le code : longueur de question, appels d'outils, max_tokens"]
    D --> E["5. AWS Budgets + alarmes CloudWatch : alerte en cas de dérive"]
    E --> F["6. Coupe-circuit : Budgets Action → politique IAM qui interdit Bedrock"]
```

## Rôle IAM de la Lambda (P3.4, ADR-0047)

```mermaid
flowchart LR
    L["Lambda rag-dev-api<br/>rôle rag-dev-api"]
    subgraph autorise["Autorisé, et rien d'autre"]
        LG["Groupe de journaux<br/>/aws/lambda/rag-dev-api<br/>CreateLogStream, PutLogEvents"]
        IP["Profils d'inférence eu.<br/>Haiku 4.5, Cohere Embed v4<br/>InvokeModel"]
        FM["Modèles eu-* uniquement<br/>InvokeModel SI via nos profils"]
        IX["Index S3 Vectors<br/>constitution-articles<br/>QueryVectors, GetVectors"]
    end
    L --> LG & IP & IX
    IP -->|"routage dans l'UE"| FM
    X["Appel direct à un modèle,<br/>région hors UE, autre index,<br/>autre groupe de journaux"]
    L -.->|refusé| X
    U["Appel non signé<br/>à la Function URL"] -.->|403| L
```

## Démarrage à froid mesuré (P3.5, ADR-0048)

```mermaid
sequenceDiagram
    participant C as Client (call_api.py, SigV4)
    participant U as Function URL (IAM)
    participant L as Lambda rag-dev-api
    participant B as Bedrock + S3 Vectors
    C->>U: POST /api/ask (signé)
    U->>U: vérifie la signature (sinon 403)
    alt environnement à froid
        U->>L: INIT : image (blocs à la demande) + imports Python
        Note over L: ~1 s (7 s au tout premier démarrage après déploiement)
        L->>L: construction du graphe (1ʳᵉ invocation)
    end
    U->>L: invocation
    L->>B: embeddings, recherche, génération
    B-->>L: extraits, réponse
    L-->>C: 200 {answer, sources}  (~2 s à chaud)
```

## Organisation Terraform (ADR-0027, ADR-0028)

```mermaid
flowchart TB
    subgraph modules["infra/modules (réutilisables, sans environnement ni compte)"]
        M1["vector-store"]
        M2["rag-api"]
        M3["frontend"]
        M4["observability"]
        M5["github-oidc"]
        M6["container-registry"]
        M7["web-acl"]
    end

    BS["infra/bootstrap<br/>bucket d'état (amorcé en local, puis migré)"]
    SH["infra/shared<br/>ECR rag-api (P3.2), OIDC GitHub (P6.1)"]

    subgraph dev["infra/envs/dev (un état par couche)"]
        D1["data"] --> D2["app"] --> D3["edge"]
        D2 --> D4["observability"]
    end
    subgraph prod["infra/envs/prod (même structure, autres valeurs)"]
        P1["data"] --> P2["app"] --> P3["edge"]
        P2 --> P4["observability"]
    end

    M1 -.-> D1 & P1
    M2 -.-> D2 & P2
    M3 & M7 -.-> D3 & P3
    M4 -.-> D4 & P4
    M5 & M6 -.-> SH
    BS --> SH --> dev & prod
```

Les flèches entre couches représentent des **contrats** (paramètres SSM ou sources de données recherchées par nom), jamais un état Terraform partagé.

## Pipeline CI/CD (ADR-0029)

```mermaid
flowchart LR
    PR["Pull request"] --> CHK["fmt · validate · tflint · checkov<br/>tests Python"]
    CHK --> PLAN["terraform plan<br/>commenté dans la PR"]
    MAIN["Fusion dans main"] --> IMG["Build image → ECR"]
    IMG --> DEV["Déploiement dev"]
    DEV --> EVAL{"Évaluation<br/>experiment.py<br/>seuils atteints ?"}
    EVAL -- non --> STOP["❌ déploiement bloqué"]
    EVAL -- oui --> APPROVE["Validation manuelle"]
    APPROVE --> PRODD["Déploiement prod"]
```

L'accès à AWS se fait par **OIDC** : GitHub obtient des identifiants **temporaires**, limités à un rôle IAM, sans aucune clé permanente.

## Correspondance avec les piliers Well-Architected

| Pilier | Mise en œuvre |
|---|---|
| Excellence opérationnelle | IaC Terraform en couches, CI/CD, évaluation automatique avant la prod, CloudWatch + LangFuse |
| Sécurité | Défense en profondeur, OAC, IAM au plus juste, OIDC, secrets SSM chiffrés, bucket privé |
| Fiabilité | Services managés multi-AZ, plafonds et limites, garde-fous de l'agent (boucles bornées) |
| Efficacité des performances | CDN, serverless, modèles Bedrock adaptés à la tâche, découpage structurel |
| Optimisation des coûts | Paiement à l'usage, ~0 € au repos, forfait CloudFront gratuit, budgets et alertes, tags de coûts |
| Durabilité | Aucune ressource allumée à vide, GPU mutualisés (Bedrock), corpus et index de petite taille |
