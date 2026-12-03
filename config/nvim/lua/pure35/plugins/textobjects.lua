return {
	"nvim-treesitter/nvim-treesitter-textobjects",
	branch = "main",
	dependencies = { "nvim-treesitter/nvim-treesitter" },
	-- loaded only when one of these keys is used
	keys = {
		{ "af", mode = { "x", "o" }, desc = "outer function" },
		{ "if", mode = { "x", "o" }, desc = "inner function" },
		{ "ac", mode = { "x", "o" }, desc = "outer class" },
		{ "ic", mode = { "x", "o" }, desc = "inner class" },
		{ "aa", mode = { "x", "o" }, desc = "outer argument" },
		{ "ia", mode = { "x", "o" }, desc = "inner argument" },
	},
	config = function()
		require("nvim-treesitter-textobjects").setup({ select = { lookahead = true } })
		local select = require("nvim-treesitter-textobjects.select").select_textobject
		local maps = {
			af = "@function.outer",
			["if"] = "@function.inner",
			ac = "@class.outer",
			ic = "@class.inner",
			aa = "@parameter.outer",
			ia = "@parameter.inner",
		}
		for lhs, query in pairs(maps) do
			vim.keymap.set({ "x", "o" }, lhs, function()
				select(query, "textobjects")
			end, { desc = query })
		end
	end,
}
