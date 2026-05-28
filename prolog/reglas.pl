% ============================================================
% Base de Conocimiento — ChatBotAI3000
% ============================================================
% Sistema experto que interpreta lenguaje natural y lo asocia
% a un comando (y por extensión a una acción) registrado en BD.
%
% HECHOS (generados dinámicamente desde Python al iniciar sesión):
%   comando(IdComando, IdAccion, NombreNormalizado).
%
% NombreNormalizado: en minúsculas, sin acentos, espacios colapsados.
% Ej:
%   comando(7,  3, 'abre la calculadora').
%   comando(12, 3, 'quiero hacer cuentas').
%   comando(20, 5, 'abre el navegador').
% ============================================================

:- dynamic(comando/3).

% ----------------------------------------------------------------
% REGLA 1 — match_comando/3
% Un comando hace match si su nombre normalizado aparece como
% substring del texto del usuario (también normalizado en Python).
% Esto permite tolerar palabras de relleno o saludos:
%   "porfa abre la calculadora ahora" matchea con 'abre la calculadora'.
% ----------------------------------------------------------------
match_comando(Texto, IdComando, IdAccion) :-
    comando(IdComando, IdAccion, Nombre),
    sub_atom(Texto, _, _, _, Nombre).

% ----------------------------------------------------------------
% REGLA 2 — mejor_match/3
% Cuando hay varios candidatos (el texto contiene varios nombres
% de comandos), elegimos el de mayor longitud por ser el más específico.
% Ej: si existen 'abre' y 'abre la calculadora', gana el segundo.
% ----------------------------------------------------------------
mejor_match(Texto, IdComando, IdAccion) :-
    findall(Len-Id-Acc, (
        match_comando(Texto, Id, Acc),
        comando(Id, Acc, Nombre),
        atom_length(Nombre, Len)
    ), Candidatos),
    Candidatos \= [],
    sort(0, @>=, Candidatos, [_-IdComando-IdAccion|_]).
