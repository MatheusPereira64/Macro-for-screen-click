# 📚 Guia de Push para Repositório Git

## Passo a Passo para Publicar no GitHub/GitLab

### 1️⃣ Inicializar o Repositório (se ainda não foi feito)

```bash
git init
```

### 2️⃣ Adicionar Todos os Arquivos

```bash
git add .
```

### 3️⃣ Fazer o Primeiro Commit

```bash
git commit -m "Initial commit: Macro Clicker com interface gráfica"
```

### 4️⃣ Criar Repositório no GitHub/GitLab

1. Acesse https://github.com (ou seu GitLab)
2. Clique em "New repository" (ou "Novo projeto")
3. Escolha um nome (ex: `macro-clicker` ou `auto-clicker`)
4. **NÃO** marque "Initialize with README" (já temos um)
5. Clique em "Create repository"

### 5️⃣ Conectar ao Repositório Remoto

Substitua `SEU_USUARIO` e `NOME_DO_REPOSITORIO` pelos seus valores:

**Para HTTPS:**
```bash
git remote add origin https://github.com/SEU_USUARIO/NOME_DO_REPOSITORIO.git
```

**Para SSH (se tiver chave configurada):**
```bash
git remote add origin git@github.com:SEU_USUARIO/NOME_DO_REPOSITORIO.git
```

### 6️⃣ Renomear Branch Principal (opcional, mas recomendado)

```bash
git branch -M main
```

### 7️⃣ Fazer Push

```bash
git push -u origin main
```

Se usar `master` em vez de `main`:
```bash
git push -u origin master
```

## 🔄 Comandos para Atualizações Futuras

Depois do primeiro push, para atualizar o repositório:

```bash
git add .
git commit -m "Descrição das mudanças"
git push
```

## 📋 Comandos Úteis

- Ver status: `git status`
- Ver histórico: `git log`
- Ver repositórios remotos: `git remote -v`
- Mudar URL remota: `git remote set-url origin NOVA_URL`
