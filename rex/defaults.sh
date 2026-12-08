#!/bin/sh
set -eu
D=com.superlogical.rex

defaults write $D Workspace.terminalFontName -string "DankMono Nerd Font Mono"
defaults write $D Workspace.terminalFallbackFontNames -array "Noto Sans JP"
defaults write $D Workspace.appearance -string system
defaults write $D Workspace.lightThemeID -string alpine-milk
defaults write $D Workspace.darkThemeID -string merino-dark
defaults write $D Workspace.tabStyle -string vertical
defaults write $D Workspace.tabBarEdge -string bottom
defaults write $D Workspace.sidebarPosition -string left
