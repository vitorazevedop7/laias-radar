import { useState } from "react";
import { api, type AuthUser, type Me } from "./api";
import { VitalSigns } from "./VitalSigns";

const LOGIN_ERRORS: Record<string, string> = {
  nao_autorizado:
    "Essa conta Google não está na lista de acesso da liga. Peça ao diretor de inovação para incluir seu e-mail.",
  email_nao_verificado: "Essa conta Google não tem o e-mail verificado.",
  sessao_expirada: "A tentativa de login expirou. Tente de novo.",
  falha_google: "O Google não respondeu como esperado. Tente de novo em instantes.",
  cancelado: "Login cancelado.",
  nao_configurado: "O login com Google ainda não foi configurado no servidor (veja “Login com Google” no README).",
};

export function loginErrorFromUrl(): string | null {
  const code = new URLSearchParams(window.location.search).get("login_erro");
  if (!code) return null;
  window.history.replaceState(null, "", window.location.pathname + window.location.hash);
  return LOGIN_ERRORS[code] ?? "Não foi possível entrar. Tente de novo.";
}

function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" width="20" height="20" aria-hidden="true">
      <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
      <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
      <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
      <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
    </svg>
  );
}

export function LoginScreen({ me, error }: { me: Me | null; error: string | null }) {
  const unavailable = me !== null && !me.login_available;
  return (
    <main className="login">
      <div className="login-scene" aria-hidden="true">
        <VitalSigns />
      </div>
      <section className="login-card">
        <p className="brand-line mono">LAIAS · Liga Acadêmica de IA Aplicada à Saúde</p>
        <h1>
          LAIAS <span>Radar</span>
        </h1>
        <p className="lede">
          IA na saúde, toda semana: artigos, notícias e vídeos escolhidos para a liga, prontos para virar post.
        </p>
        {error && (
          <p className="login-error" role="alert">
            {error}
          </p>
        )}
        {unavailable ? (
          <p className="login-error" role="status">
            {LOGIN_ERRORS.nao_configurado}
          </p>
        ) : (
          <a className="btn google" href="/api/auth/login">
            <GoogleMark />
            Entrar com Google
          </a>
        )}
        <p className="fine mono">Acesso restrito aos membros autorizados da liga.</p>
      </section>
    </main>
  );
}

export function UserChip({ user, localMode }: { user: AuthUser; localMode: boolean }) {
  const [busy, setBusy] = useState(false);
  const logout = async () => {
    setBusy(true);
    try {
      await api.logout();
    } finally {
      window.location.href = "/";
    }
  };
  const initials = user.name
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? "")
    .join("");
  return (
    <div className="user-chip" title={user.email}>
      {user.picture ? (
        <img src={user.picture} alt="" referrerPolicy="no-referrer" />
      ) : (
        <span className="avatar mono" aria-hidden="true">
          {initials}
        </span>
      )}
      <span className="who">
        {user.name.split(" ")[0]}
        {user.is_admin && <i className="mono">admin</i>}
      </span>
      {localMode ? (
        <span className="mono muted">modo local</span>
      ) : (
        <button type="button" className="btn small link" onClick={logout} disabled={busy}>
          Sair
        </button>
      )}
    </div>
  );
}
