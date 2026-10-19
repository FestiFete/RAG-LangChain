"""rag_app — l'assistant RAG sur la Constitution, en version de production.

Les scripts à la racine du dépôt sont le laboratoire pédagogique (tags v1 à v4) ; ce paquet en est la
réorganisation testable et configurable (ADR-0034) :

    config      réglages lus dans les variables d'environnement (préfixe RAG_)
    providers   fabrique du LLM et des embeddings (Ollama en local, Bedrock en production)
    chunking    découpage structurel : un chunk par article, alinéas numérotés
    store       accès aux articles (recherche sémantique, recherche exacte par numéro)
    agent       agent à outils LangGraph (premier appel imposé)
    ingest      (ré)indexation du corpus
"""
