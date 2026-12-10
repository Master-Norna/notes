# `curl -sS` fails in PowerShell 5.1: that `curl` is an alias for `Invoke-WebRequest`

Run the same command on Windows in two PowerShell versions:

```powershell
curl -sS https://example.com
```

`powershell.exe` (5.1.26100.9818) reports:

```
Invoke-WebRequest : A parameter cannot be found that matches parameter name 'sS'.
```

`pwsh.exe` (7.6.10) prints the HTML. The error does not even contain the word `curl`; it names `Invoke-WebRequest` directly. In 5.1, `curl` is not curl.

## `Get-Command` says Alias, not Application

Look the name up in 5.1:

```powershell
PS> Get-Command curl

Name     CommandType Definition
----     ----------- ----------
curl           Alias Invoke-WebRequest
```

5.1 ships a set of aliases pointing at `Invoke-WebRequest`, and `curl` and `wget` are two of them. So `curl -sS` is really `Invoke-WebRequest -sS`, and parameter binding fails on `-sS`. `Get-Alias` lists the whole set:

```powershell
Get-Alias | Where-Object Definition -like 'Invoke-*'
```

The same name in 7:

```powershell
PS> Get-Command curl

Name     CommandType Source
----     ----------- ------
curl.exe Application C:\WINDOWS\system32\curl.exe
```

`curl` is now `curl.exe`, an Application, version 8.23.0 here. `wget` no longer exists as a name in 7 (if some `wget.exe` were on PATH it would resolve to that; there is none on this machine), and `sc` went from an alias for `Set-Content` to `sc.exe`. The `sc` case bites harder: in 5.1 `sc query` fails with `Cannot process command because of one or more missing mandatory parameters: Value.`, while in 7 it lists every service.

| Name | 5.1 | 7 |
| --- | --- | --- |
| `curl` | Alias → `Invoke-WebRequest` | Application → `curl.exe` |
| `wget` | Alias → `Invoke-WebRequest` | no such name |
| `sc` | Alias → `Set-Content` | Application → `sc.exe` |
| `where` | Alias → `Where-Object` (plus `where.exe`) | same |
| `sort` | Alias → `Sort-Object` | same |

`where` is still an alias in both, and `where.exe` exists alongside it. `where powershell` prints nothing at all in 5.1 — `Where-Object` treats `powershell` as a property name and compares against it; `where.exe powershell` is what lists the executable's path. `where.exe python` on this machine prints both interpreters on PATH:

```
E:\聊天记录\.yan\环境\py\Scripts\python.exe
D:\Program Files\python.exe
```

To find out which program a name runs, `where.exe` is more direct than `Get-Command`: `Get-Command` answers "what will PowerShell resolve this to", `where.exe` answers "what is on PATH".

`Invoke-WebRequest` and curl do not share parameters. curl's `-o file` is `-OutFile file`, `-H "K: V"` is `-Headers @{K='V'}`, `-X POST` is `-Method Post`. Paste curl's flags in and 5.1 ends in a binding failure while 7 hands them to `curl.exe` — neither side is half right; each reads the same characters by its own grammar.

The two commands also return different things. `Invoke-WebRequest` returns an object: `StatusCode` is 200, `Content` is 577 characters of HTML, `Headers` is keyed. `curl.exe` writes the HTML to stdout as a string or bytes. One can be piped into a property lookup, the other has to be parsed. Which one you pick is part of the script's interface, not just its name.

`Get-Alias` in 5.1 also shows `ls`, `cat`, `rm`, `cp`, `mv`, `kill`, `ps`, `tee`, `select`, `foreach` — short names for interactive use. A script that uses them makes the reader substitute once in their head and again when it crosses platforms. Full names cost a few characters and save both passes.

## The name goes through the resolver; the program comes last

PowerShell looks a command up in this order: Alias, Function, Cmdlet, Application. Aliases come first, so 5.1's `curl` never reaches `C:\Windows\System32\curl.exe`. `Get-Command -All` shows both layers:

```
5.1: curl (Alias), curl.exe (Application)
7:   curl.exe (Application)
```

![The same curl: 5.1 stops at ① Alias, so ② functions and ④ curl.exe never get reached; in 7 ① is empty, so a defined function stops at ② and otherwise it falls through to curl.exe](assets/fig1_resolution.png)

7 has no `curl` alias, but a function still shadows `curl.exe`:

```powershell
PS> function curl { "function wins" }
PS> curl
function wins
```

The same function cannot shadow anything in 5.1: aliases come before functions, `curl` still goes to `Invoke-WebRequest`, and it complains about a missing `Uri`. The same line, `function curl`, takes effect in one version and is swallowed by the alias in the other. That is what the resolution order looks like in practice.

If you want the curl program, write `curl.exe`:

```powershell
curl.exe -sS -o NUL -w "%{http_code}" https://example.com
```

In 5.1 you can also drop the alias for the current session:

```powershell
Remove-Item Alias:curl
```

After that `curl` resolves as an Application and `-sS` works. Nothing is written to disk; closing the window restores it. That fixes the current session, not the script on someone else's machine.

`Set-Alias` to point the name at `curl.exe` behaves differently in the two versions. In 7, `Set-Alias curl curl.exe` just works — a new alias shadowing an application. In 5.1 the same line fails:

```
The AllScope option cannot be removed from the alias 'curl'.
```

The built-in `curl` alias carries `AllScope`, so it cannot be repointed in place; `Remove-Item Alias:curl` has to come first. An alias is not an ordinary variable, and its options take part in resolution. `(Get-Command curl).Options` shows `AllScope` in 5.1 and nothing in 7.

`-NoProfile` only skips the user profile; built-in aliases stay. Every test above ran with `-NoProfile`, and 5.1's `curl` still resolved to `Invoke-WebRequest` — aliases are created when the engine initialises, not by a profile.

`Get-Alias` counts 153 entries here in 5.1 and 135 in 7, including module-loaded ones; that is not the default table. The few dozen that exist at session start are the ones that matter. The count moves with modules, so `Get-Command` is the more reliable check.

The `&` in a URL is another spot. In 5.1, `curl.exe -sS https://example.com/?a=1&b=2` is a syntax error:

```
The ampersand (&) character is not allowed. The & operator is reserved for future use; wrap an ampersand in double quotation marks ("&") to pass it as part of a string.
```

In 7 the same `&` has a second job as the background operator. The command no longer fails to parse; it runs the `curl.exe` half as a background job and looks for a command named `b=2`. Quote the URL in both (`'https://example.com/?a=1&b=2'`) and the two agree.

`%` is an alias too, for `ForEach-Object`. With `curl.exe -w %{http_code}` unquoted, `%` is claimed before curl ever sees it and the parse fails with an `outputFormat` error; `-w "%{http_code}"` hands it to curl. Every character on the line goes through PowerShell's parser before the program gets a turn.

For a script that must run on both versions, check `$PSVersionTable.PSEdition` first: `Desktop` for 5.1, `Core` for 7. Name resolution follows the edition, not the minor version number.

## The reverse trap: in 7 the arguments are not curl's either

Move the 5.1 line to 7:

```powershell
curl -Uri https://example.com -UseBasicParsing
```

5.1 goes through `Invoke-WebRequest` and returns `StatusCode 200` with 577 characters of `Content`. In 7 `curl` is `curl.exe`, which splits `-Uri` into the short option `-U` plus the argument `ri`; `-U` is the proxy user, so it stops at `Enter proxy password for user 'seBasicParsing'`. The same line is wrong on both sides, just not in the same way.

The failure models differ as well: `curl.exe` returns a non-zero exit code and the script has to check `$LASTEXITCODE`; `Invoke-WebRequest` throws and goes through `try/catch` or `-ErrorAction`. Bring the "look at the exit code" habit into PowerShell and you have to catch `$LASTEXITCODE` yourself, or a failure reads as success.

That is the price of the alias: `Invoke-WebRequest` returns objects (`StatusCode`, `Content`, `Headers`), curl returns a byte stream; the former needs `-UseBasicParsing` to stay off the IE engine, the latter never had one. Paste a curl command into PowerShell and what you get is often not the program you meant, but a shell with the same name.

The pipeline adds one more layer. `$OutputEncoding` is `us-ascii` in 5.1 and `utf-8` in 7 (Microsoft lists it as a breaking change in "Differences between Windows PowerShell 5.1 and PowerShell 7.x"). So in 5.1, bytes fetched by `curl.exe` get encoded as ASCII on the way into the pipeline and anything non-ASCII becomes `?`; `curl.exe` is fine, the consumer is not. To keep raw bytes, redirect to a file or set `[Console]::OutputEncoding` explicitly, rather than letting a default decide.

The most common need in a script is download-then-verify:

```powershell
curl.exe -sSL -o tool.zip https://example.com/tool.zip
(Get-FileHash tool.zip -Algorithm SHA256).Hash
```

Both lines run on 5.1 and 7 as long as `curl.exe` is on PATH — shipped since Windows 10 build 17063 at `C:\Windows\System32\curl.exe` (Microsoft's January 2018 announcement, [Tar and Curl Come to Windows!](https://devblogs.microsoft.com/commandline/tar-and-curl-come-to-windows/)). `Invoke-WebRequest -OutFile` downloads too, but 5.1 parses through the IE engine by default and needs an explicit `-UseBasicParsing`; 7 already defaults to basic parsing.

`ps` is the same story. Both versions alias `ps` to `Get-Process` and `kill` to `Stop-Process`; on pwsh on Linux, `ps` should be the system program. Writing `ps` or `Get-Process` decides whether the script means the same thing on both platforms.

## Ask what a name is before scripting it

Across versions and machines, `curl` is not a precise enough name. `#requires -Version 7` blocks a version, not a name resolution; within a single 7.x, a profile or a function can still change what `curl` means. Before writing the line, run `Get-Command curl`: if `CommandType` is `Alias`, the name points at something else and `Definition` says what. Want curl's behaviour, write `curl.exe`; want PowerShell objects, use `Invoke-WebRequest`'s own parameters. The two grammars do not mix, and when they are mixed the name in the error message is often not the program you had in mind — the name goes through the resolver before any program gets a turn.
