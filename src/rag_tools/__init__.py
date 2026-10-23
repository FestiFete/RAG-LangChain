"""rag_tools — les outils de l'agent, HORS de l'agent (P8.1, ADR-0072).

L'agent raisonne ; les outils agissent. Ils vivent ici, dans une Lambda à part, que la Gateway AgentCore
exposera en MCP (P8.2) : n'importe quel agent pourra les appeler, sans connaître S3 Vectors.

    tools     les deux outils : get_article (sans Bedrock) et search_constitution (embedding + recherche)
    handler   point d'entrée Lambda, au format d'une cible de Gateway AgentCore
    tool_schemas.json   ce que le LLM voit des outils (nom, description, arguments) ; lu par Terraform (P8.2)

Dépendances : la bibliothèque standard et boto3 (fourni par le runtime Lambda). Ni LangChain, ni image.
"""
