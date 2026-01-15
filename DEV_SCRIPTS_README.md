# 🔒 Scripts de Desenvolvimento

## ⚠️ IMPORTANTE: Segurança

Os scripts `publicar_atualizacao.bat` e `publicar_atualizacao.py` **NÃO** estão no repositório público por questões de segurança.

Esses scripts fazem `git push` automaticamente e não devem estar acessíveis publicamente.

## 📝 Como usar os scripts de publicação

### Opção 1: Criar localmente (recomendado)

Se você é o desenvolvedor do projeto, crie os scripts localmente:

1. Crie `auto_clicker/publicar_atualizacao.bat` (copie do template abaixo)
2. Crie `auto_clicker/publicar_atualizacao.py` (copie do template abaixo)
3. **NÃO** faça commit desses arquivos

### Opção 2: Usar manualmente

Execute os comandos manualmente:

```bash
# 1. Atualizar versão
echo 1.0.1 > auto_clicker/VERSION.txt

# 2. Gerar executável
cd auto_clicker
build_exe.bat

# 3. Commit e push
cd ..
git add auto_clicker/VERSION.txt executables/MacroClicker.exe
git commit -m "Atualização para v1.0.1"
git push origin main
```

## 🔐 Por que não commitar?

- Scripts que fazem `git push` podem ser perigosos se caírem em mãos erradas
- Mesmo que requeira autenticação, é melhor prática não expor scripts de deploy
- Mantém o repositório mais limpo e focado no código do usuário

## 📋 Template dos Scripts

Os scripts estão disponíveis apenas localmente para o desenvolvedor.
