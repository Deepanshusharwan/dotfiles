return {
	"linux-cultist/venv-selector.nvim",
	branch = "main",
	dependencies = { "nvim-telescope/telescope.nvim" },
	ft = "python", -- only loads when a python file is opened
	cmd = "VenvSelect",
	keys = {
		{ "<leader>vs", "<cmd>VenvSelect<cr>", desc = "Select Python venv" },
	},
	opts = {},
}
