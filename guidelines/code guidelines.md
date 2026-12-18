## Princípios Gerais
- Priorizar código simples e legível.
- Evitar duplicação de código (DRY - Don't Repeat Yourself).
- Seguir o princípio KISS (Keep It Simple, Stupid).
- Aplicar SOLID quando fizer sentido.
- Preferir composição em vez de herança.

## Nomenclatura
- Utilizar nomes claros e descritivos para variáveis, funções e classes.
- Evitar abreviações desnecessárias.
- Manter consistência nos padrões de nomenclatura.

## Comentários
- **Não escrever comentários** - o código deve se auto explicar na leitura.
- Se surgir a necessidade de comentar, refatorar: extrair função com nome descritivo, renomear variável ou simplificar a lógica.
- Nunca escrever comentários narrativos que apenas repetem o código (ex: `# incrementa o contador`, `// valida o input`).
- Nunca escrever comentários explicando o que a IA fez ou marcando etapas de implementação.
- Exceções aceitáveis:
  - Documentação exigida por convenção da linguagem ou ferramenta (YARD, JSDoc público, docstrings de API).
  - Diretivas de lint ou compilador (ex: `# rubocop:disable`, `// eslint-disable-next-line`).
  - Referência externa que o código não consegue expressar - link para issue, spec ou changelog justificando um workaround não óbvio.
- Ao alterar código existente, não introduzir comentários novos; remover comentários narrativos e obsoletos dos trechos que já estão sendo modificados.

## Funções
- Devem possuir responsabilidade única.
- Devem ser pequenas e focadas.
- Evitar efeitos colaterais sempre que possível.
- Preferir retorno explícito.

## Estrutura do Código
- Organizar arquivos e pastas por domínio ou funcionalidade.
- Remover código morto e comentários obsoletos do trecho que a tarefa altera.
- Evitar lógica complexa aninhada.
- Refatoração oportunista é vedada: fora do trecho que a tarefa já altera, não
  renomear, mover, reestruturar nem reorganizar código.
  - Melhoria identificada fora do trecho vira sugestão ou card novo
    (`guidelines/conduct.md` §Escopo).
- **Seguir o Stepdown Rule (Top-Down Rule)** - organizar funções em níveis decrescentes de abstração.
  - Código deve ser lido como uma narrativa de cima para baixo.
  - Funções de alto nível no topo, detalhes de implementação abaixo.
  - Cada função deve chamar funções um nível abaixo em abstração.
  - Exemplo: `processOrder()` → `validateOrder()` → `checkInventory()` → `queryDatabase()`

## Tratamento de Erros
- Não ignorar exceções silenciosamente.
- Registrar erros relevantes em logs.
- Retornar mensagens de erro claras e consistentes.

## Testes
- Criar testes unitários para regras de negócio.
- Garantir cobertura das funcionalidades críticas.
- Testes devem ser independentes e reproduzíveis.
- Corrigir testes quebrados antes de adicionar novas funcionalidades.
- **Testar caminhos de erro, não apenas caminho feliz** - testes que só passam não detectam bugs reais.
  - **Estado guardado em vários passos** (troca de arquivos, migração ou conversão de banco, gravação de chave ou configuração): a falha ou a morte do processo pode vir em qualquer passo, e o que importa é a execução seguinte. Casos escolhidos à mão deixam a maioria das combinações de fora; o teste percorre todas:
    - Escrever antes as invariantes ("o dado do usuário nunca some", "o app nunca fica travado para sempre"). Cada caso confere as invariantes, não um resultado específico.
    - Passar as operações (gravar, renomear, apagar) por um ponto injetável e rodar o fluxo falhando na 1ª, na 2ª, … até a última; em cada ponto, simular também a morte do processo. Depois, rodar de novo sem falha e conferir as invariantes.
    - Repetir a partir de cada estado possível em disco, inclusive restos de execução interrompida.
    - O ponto injetável só faz a operação real falhar ou parar; o resto continua real (ver "Specs devem validar comportamento real").
    - O que o teste local não cobre (hardware ou fabricante, queda de energia antes do `fsync`, restauração de backup) vira decisão registrada ou teste em aparelho, nunca lacuna implícita.
    - Com esse teste passando, a revisão olha só o que ficou fora dele, em vez de procurar caso a caso.
    - Exemplo: PR #54 do `app.notifier_listener` (criptografia do banco), em que cada rodada de revisão achou um passo novo cuja falha perdia o histórico ou travava o app.
- **Evitar duplicação em specs** - usar `shared_context`, `shared_examples` e helpers para setup comum.
- **Specs devem validar comportamento real** - se você introduzir um bug e os testes continuarem passando, os testes estão mockando demais.
- **Jobs assíncronos devem ter specs** - validar tratamento de erro e notificações.
- **Helpers devem ser extraídos quando há 3+ repetições** - exemplo: `mock_error`, `setup_mocks`.

## Qualidade
- Executar lint antes de realizar commits.
- Resolver warnings relevantes do lint.
- Utilizar formatação automática do projeto.
- Seguir os padrões existentes do projeto — estrutura, organização em camadas e
  arquitetura — sem criar padrão paralelo para o mesmo problema.
- Evitar dependências desnecessárias.
- Dependência nova exige justificativa: o que resolve, por que as existentes não
  servem e qual o custo de manutenção. Sem justificativa, não entra.

## Performance
- Priorizar legibilidade antes de otimizações prematuras.
- Medir gargalos antes de otimizar.
- Evitar consultas, loops ou operações redundantes.

## Queries e ActiveRecord
- **Sempre usar `.includes` para eager loading** - evita N+1 queries quando acessar associações.
  - Exemplo: `BankAccount.includes(:account).find_by(...)` ao invés de `BankAccount.find_by(...)`
- **Usar `.joins` quando não precisar dos dados da associação** - apenas para filtrar.
- **Preferir queries específicas a lazy loading** - carregar dados de uma vez ao invés de múltiplas queries.

## Pull Requests
- Manter PRs pequenos e focados.
- Incluir descrição clara das alterações.
- Garantir que testes e lint estejam passando.