function Header(el)
    local title = pandoc.utils.stringify(el.content)

    if el.level == 1 then
        return pandoc.RawBlock('latex', '\\cvname{' .. title .. '}')
    elseif el.level == 2 then
        return pandoc.RawBlock('latex', '\\cvsection{' .. title .. '}')
    else
        return pandoc.RawBlock('latex', '\\cvsubsection{' .. title .. '}')
    end
end
