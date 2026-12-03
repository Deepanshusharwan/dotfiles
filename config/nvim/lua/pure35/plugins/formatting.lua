return {
	"stevearc/conform.nvim",
	event = { "BufReadPre", "BufNewFile" },
	config = function()
		local conform = require("conform")

		conform.setup({
			formatters_by_ft = {
				javascript = { "prettier" },
				typescript = { "prettier" },
				javascriptreact = { "prettier" },
				typescriptreact = { "prettier" },
				svelte = { "prettier" },
				css = { "prettier" },
				html = { "prettier" },
				json = { "prettier" },
				yaml = { "prettier" },
				markdown = { "prettier" },
				graphql = { "prettier" },
				liquid = { "prettier" },
				lua = { "stylua" },
				python = { "ruff_organize_imports", "ruff_format" },
				go = { "goimports", "gofumpt" },
				c = { "clang-format" },
				cpp = { "clang-format" },
			},
			formatters = {
				-- no line wrapping: ruff's max line-length (320) / clang-format ColumnLimit 0
				ruff_format = {
					prepend_args = { "--config", "line-length=320" },
				},
				["clang-format"] = {
					prepend_args = { "--fallback-style={BasedOnStyle: LLVM, ColumnLimit: 0}" },
				},
			},
			-- format_on_save = {
			--   lsp_fallback = true,
			--   async = false,
			--   timeout_ms = 1000,
			-- },
		})

		vim.api.nvim_create_autocmd("InsertLeave", {
			callback = function()
				require("conform").format({
					lsp_fallback = true,
					async = false,
					timeout_ms = 1000,
				})
			end,
		})
	end,
}
