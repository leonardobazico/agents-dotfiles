SHARED_DIR  := $(CURDIR)/shared
HARNESS_DIR := $(CURDIR)/harnesses

AGENTS_MD_TARGETS := $(HOME)/.agents $(HOME)/.claude $(HOME)/.codex $(HOME)/.gemini/config
SKILLS_TARGETS    := $(HOME)/.agents/skills $(HOME)/.claude/skills $(HOME)/.gemini/config/skills

HARNESSES       := claude opencode codex
TARGET_claude   := $(HOME)/.claude
TARGET_opencode := $(HOME)/.config/opencode
TARGET_codex    := $(HOME)/.codex

TOOLS_DIR        := $(CURDIR)/tools
TOOLS            := beads usage

TOOL_TARGETS_beads       := antigravity bin
TARGET_beads_antigravity := $(HOME)/.gemini/config
TARGET_beads_bin         := $(HOME)/.local/bin

TOOL_TARGETS_usage    := bin opencode
TARGET_usage_bin      := $(HOME)/.local/bin
TARGET_usage_opencode := $(HOME)/.config/opencode

STOW_PACKAGE         := $(CURDIR)/scripts/stow-package.sh
INSTALL_DEPENDENCIES := $(CURDIR)/scripts/install-dependencies.sh
INSTALL_PLUGINS      := $(CURDIR)/scripts/install-plugins.sh
SETUP_GIT_FOR_AGY    := $(CURDIR)/scripts/setup_git_for_agy.py

# Each tool stows once per harness it targets. Flattening the two axes into
# <tool>/<harness> pairs lets one foreach drive every tool recipe, and names the
# pair so $(subst /,_,...) reaches its TARGET_<tool>_<harness> variable.
TOOL_PAIRS = $(foreach t,$(TOOLS),$(if $(TOOL_TARGETS_$(t)),,$(error no TOOL_TARGETS_$(t) declared for tool '$(t)'))$(foreach h,$(TOOL_TARGETS_$(t)),$(t)/$(h)))

.DEFAULT_GOAL := help
.PHONY: \
	link-skills unlink-skills relink-skills \
	link-agents-md unlink-agents-md relink-agents-md \
	link-harnesses unlink-harnesses relink-harnesses \
	link-tools unlink-tools relink-tools \
	link-all unlink-all relink-all \
	setup-rtk teardown-rtk \
	setup-beads teardown-beads beads-push \
	setup-usage usage-summary usage-current usage-review-next \
	install-dependencies \
	setup-dev \
	setup-git-for-agy \
	install-plugins \
	cache-tokenizers \
	help

link-skills: ##@skills Link skills to agent discovery paths
	@$(foreach t,$(SKILLS_TARGETS), \
		mkdir -p $(t) && \
		stow --verbose --dir=$(SHARED_DIR) --target=$(t) --stow skills && ) true

unlink-skills: ##@skills Unlink skills from agent discovery paths
	@$(foreach t,$(SKILLS_TARGETS), \
		stow --verbose --dir=$(SHARED_DIR) --target=$(t) --delete skills && ) true

relink-skills: ##@skills Relink skills (update after changes)
	@$(foreach t,$(SKILLS_TARGETS), \
		mkdir -p $(t) && \
		stow --verbose --dir=$(SHARED_DIR) --target=$(t) --restow skills && ) true

link-agents-md: ##@agents Link agents markdown to agent discovery paths
	@$(foreach t,$(AGENTS_MD_TARGETS), \
		mkdir -p $(t) && \
		stow --verbose --dir=$(SHARED_DIR) --target=$(t) --stow agents-md && ) true

unlink-agents-md: ##@agents Unlink agents markdown from agent discovery paths
	@$(foreach t,$(AGENTS_MD_TARGETS), \
		stow --verbose --dir=$(SHARED_DIR) --target=$(t) --delete agents-md && ) true

relink-agents-md: ##@agents Relink agents markdown (update after changes)
	@$(foreach t,$(AGENTS_MD_TARGETS), \
		mkdir -p $(t) && \
		stow --verbose --dir=$(SHARED_DIR) --target=$(t) --restow agents-md && ) true

link-harnesses: ##@harness Link every per-harness config package
	@$(foreach h,$(HARNESSES), $(STOW_PACKAGE) link $(HARNESS_DIR)/$(h) $(TARGET_$(h)) && ) true

unlink-harnesses: ##@harness Unlink every per-harness config package and restore backups
	@$(foreach h,$(HARNESSES), $(STOW_PACKAGE) unlink $(HARNESS_DIR)/$(h) $(TARGET_$(h)) && ) true

relink-harnesses: ##@harness Relink every per-harness config package
	@$(foreach h,$(HARNESSES), $(STOW_PACKAGE) relink $(HARNESS_DIR)/$(h) $(TARGET_$(h)) && ) true

link-tools: ##@tools Link every tool package to its harness targets
	@$(foreach p,$(TOOL_PAIRS), $(STOW_PACKAGE) link $(TOOLS_DIR)/$(p) $(TARGET_$(subst /,_,$(p))) && ) true

unlink-tools: ##@tools Unlink every tool package and restore backups
	@$(foreach p,$(TOOL_PAIRS), $(STOW_PACKAGE) unlink $(TOOLS_DIR)/$(p) $(TARGET_$(subst /,_,$(p))) && ) true

relink-tools: ##@tools Relink every tool package (update after changes)
	@$(foreach p,$(TOOL_PAIRS), $(STOW_PACKAGE) relink $(TOOLS_DIR)/$(p) $(TARGET_$(subst /,_,$(p))) && ) true

setup-usage: ##@tools Link usage-log and its OpenCode plugin, and install the Antigravity plugin when agy is on PATH
	$(TOOLS_DIR)/usage/setup-usage.sh
	@$(MAKE) link-tools TOOLS=usage TARGET_usage_bin="$(TARGET_usage_bin)" TARGET_usage_opencode="$(TARGET_usage_opencode)" || { \
		status=$$?; echo "setup-usage: partial setup; Antigravity plugin handled but tool linking failed" >&2; exit $$status; }

usage-summary: ##@tools Summarize this machine's usage log into beads after confirmation
	$(TOOLS_DIR)/usage/bin/usage-log summary

usage-current: ##@tools Show this machine's unsummarized usage through today; writes nothing
	$(TOOLS_DIR)/usage/bin/usage-log current

usage-review-next: ##@tools Close the open usage review and create the next, deferred a month
	$(TOOLS_DIR)/usage/bin/usage-log review-next

setup-rtk: ##@rtk Install rtk integrations
	$(TOOLS_DIR)/rtk/setup-rtk.sh

teardown-rtk: ##@rtk Remove rtk integrations and restore adopted files
	$(TOOLS_DIR)/rtk/setup-rtk.sh --uninstall

setup-beads: ##@beads Install or upgrade bd and link its tool packages
	$(TOOLS_DIR)/beads/setup-beads.sh
	@$(MAKE) link-tools TOOLS=beads TARGET_beads_antigravity="$(TARGET_beads_antigravity)" TARGET_beads_bin="$(TARGET_beads_bin)" || { \
		status=$$?; echo "setup-beads: partial setup; bd installed but tool linking failed" >&2; exit $$status; }

beads-push: ##@beads Push the private beads store after a secret and home-path scan
	$(TOOLS_DIR)/beads/beads-push.sh

beads-join: ##@beads Join this machine to the private beads store (asks for its git URL)
	$(TOOLS_DIR)/beads/join-private-store.sh

teardown-beads: ##@beads Unlink beads tool packages and restore adopted files
	$(TOOLS_DIR)/beads/setup-beads.sh --uninstall
	@$(MAKE) unlink-tools TOOLS=beads TARGET_beads_antigravity="$(TARGET_beads_antigravity)" TARGET_beads_bin="$(TARGET_beads_bin)" || { \
		status=$$?; echo "teardown-beads: partial teardown; tool unlinking failed" >&2; exit $$status; }

install-dependencies: ##@setup Install harness CLIs and repo tooling via Homebrew
	$(INSTALL_DEPENDENCIES)

setup-dev: install-dependencies ##@setup Install repo tooling and the pre-commit hooks
	pre-commit install --install-hooks

setup-git-for-agy: ##@setup Allowlist global git config paths in Antigravity settings.json
	$(SETUP_GIT_FOR_AGY)

install-plugins: ##@plugins Install every plugin the manifest marks auto
	$(INSTALL_PLUGINS)

cache-tokenizers: ##@tokens Pre-download tokenizers used by the count-tokens skill
	$(SHARED_DIR)/skills/count-tokens/scripts/cache_tokenizers.py

link-all: link-skills ##@setup Link everything
	@$(MAKE) link-agents-md
	@$(MAKE) link-harnesses
unlink-all: unlink-skills ##@setup Unlink everything
	@$(MAKE) unlink-harnesses
	@$(MAKE) unlink-agents-md
relink-all: relink-skills ##@setup Relink everything (update after changes)
	@$(MAKE) relink-agents-md
	@$(MAKE) relink-harnesses

######################################################
################### help generator ###################
######################################################

#COLORS
GREEN  := $(shell tput -Txterm setaf 2)
WHITE  := $(shell tput -Txterm setaf 7)
YELLOW := $(shell tput -Txterm setaf 3)
RESET  := $(shell tput -Txterm sgr0)

HELP_DOCS = \
	%help; \
	while(<>) { push @{$$help{$$2 // 'options'}}, [$$1, $$3] if /^([a-zA-Z\-]+)\s*:.*\#\#(?:@([a-zA-Z\-]+))?\s(.*)$$/ }; \
	print "usage: make [target]\n\n"; \
	for (sort keys %help) { \
	print "${WHITE}$$_:${RESET}\n"; \
	for (@{$$help{$$_}}) { \
	$$sep = " " x (48 - length $$_->[0]); \
	print "  ${YELLOW}$$_->[0]${RESET}$$sep${GREEN}$$_->[1]${RESET}\n"; \
	}; \
	print "\n"; }

help: ##@other Show this help
	@perl -e '$(HELP_DOCS)' $(MAKEFILE_LIST)
