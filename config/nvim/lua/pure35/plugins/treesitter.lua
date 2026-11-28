return {
  "nvim-treesitter/nvim-treesitter",
  branch = "main",
  lazy = false, -- the main branch does not support lazy-loading
  build = ":TSUpdate",
  dependencies = {
    "windwp/nvim-ts-autotag",
  },
  config = function()
    local languages = {
      "json", "python", "javascript", "typescript", "yaml", "html", "css",
      "markdown", "markdown_inline", "graphql", "bash", "lua", "vim",
      "dockerfile", "gitignore", "query", "vimdoc", "c", "go",
    }
    -- installs only the missing parsers (needs the `tree-sitter` CLI)
    require("nvim-treesitter").install(languages)

    -- highlighting + indentation, skipping big files
    vim.api.nvim_create_autocmd("FileType", {
      callback = function(args)
        local buf = args.buf
        local ok, stats = pcall(vim.uv.fs_stat, vim.api.nvim_buf_get_name(buf))
        if ok and stats and stats.size > 100 * 1024 then
          return
        end
        if pcall(vim.treesitter.start, buf) then
          vim.bo[buf].indentexpr = "v:lua.require'nvim-treesitter'.indentexpr()"
        end
      end,
    })

    -- incremental selection: uses Neovim's built-in treesitter `an` / `in`
    vim.keymap.set("n", "<C-space>", "van", { remap = true, desc = "Init node selection" })
    vim.keymap.set("x", "<C-space>", "an", { remap = true, desc = "Expand node selection" })
    vim.keymap.set("x", "<bs>", "in", { remap = true, desc = "Shrink node selection" })

    -- autotag (standalone setup, no longer a treesitter module)
    require("nvim-ts-autotag").setup()
  end,
}
