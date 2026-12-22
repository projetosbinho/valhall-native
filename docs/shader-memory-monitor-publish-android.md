# Shader Memory Monitor — acesso e mini janela Android

O painel atual está em [docs/shader-memory-monitor.html](./shader-memory-monitor.html). Ele consulta a API pública do GitHub Actions e atualiza enquanto a página permanece aberta. Este arquivo na branch de trabalho ainda não equivale a uma URL pública hospedada: GitHub Pages precisa ser ativado/configurado no repositório e publicado a partir de uma fonte permitida.

## Publicar como URL pública (GitHub Pages)

1. Abra **Settings → Pages** no repositório.
2. Em **Build and deployment**, escolha **Deploy from a branch**.
3. Selecione a branch e pasta de origem permitidas pelas configurações Pages; para publicar o HTML em `docs/`, selecione a branch de trabalho e a pasta `/docs` se essa origem estiver disponível.
4. Salve e aguarde o deploy; verifique o endereço fornecido por Pages e abra `shader-memory-monitor.html`.
5. Se Pages não permitir publicar direto da branch de feature ou se o projeto preferir preservar a publicação principal, configure um workflow Pages separado com aprovação explícita. Não mesclar esta branch automaticamente nem alterar `main`.

**Importante:** apenas adicionar um workflow ou arquivo HTML no Git não cria uma URL hospedada. O estado de Pages precisa ser configurado/ativado no repositório e o deploy precisa terminar com sucesso.

## Android: atalho versus mini janela flutuante

- **Atalho/PWA:** abrir o painel no navegador e usar “Adicionar à tela inicial” dá acesso rápido, mas não sobrepõe outros aplicativos.
- **Mini janela real (overlay):** exige um app Android separado ou integração nativa, permissão especial “Exibir sobre outros apps” (`SYSTEM_ALERT_WINDOW`), serviço/overlay e controles para iniciar/parar. Android 13 pode restringir execução em segundo plano; o comportamento deve ser testado no aparelho.
- O HTML sozinho não consegue criar uma janela flutuante de sistema. Não pedir a permissão overlay nem iniciar serviço sem ação explícita do usuário.
- A janela deve ser pequena, movível, fechável, não bloquear toques do app por trás e mostrar apenas status/percentual/link. Não exibir credenciais ou tokens GitHub.
- Para uma primeira prova de conceito segura, construir um app Android mínimo separado, sem tocar no core Valhall, e testar manualmente em Android 13; depois integrar só se o usuário aprovar.

## Estado de publicação

- Painel HTML: implementado na branch de shader memory.
- URL Pages pública: **não publicada / precisa configuração e deploy**.
- PWA/atalho: possível com o site hospedado, não é overlay de sistema.
- Overlay Android nativo: **estudo documentado; ainda não implementado**.
- `main`: não alterada.
