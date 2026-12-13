' Anime Hub - abre o site sem mostrar a janela preta do console.
' Duplo clique neste arquivo (ou no atalho "Anime Hub") e o navegador abre o site.
Option Explicit
Dim sh, fso, pasta, alvo
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
pasta = fso.GetParentFolderName(WScript.ScriptFullName)
alvo = pasta & "\Abrir_Anime_Hub.bat"
If Not fso.FileExists(alvo) Then
  MsgBox "Nao achei Abrir_Anime_Hub.bat nesta pasta:" & vbCrLf & pasta, 16, "Anime Hub"
  WScript.Quit 1
End If
sh.CurrentDirectory = pasta
' 0 = janela oculta, False = nao esperar terminar
sh.Run """" & alvo & """", 0, False
