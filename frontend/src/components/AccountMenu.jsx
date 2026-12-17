import { useImperativeHandle, useRef, useState } from "react";
import { api } from "../api";

export default function AccountMenu({ account, onChange, ref }) {
  const dialog = useRef(null);
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useImperativeHandle(ref, () => ({
    open(nextMode = "login") {
      setMode(nextMode);
      setError("");
      dialog.current.showModal();
    },
  }));

  async function submit(event) {
    event.preventDefault();
    if (pending) return;
    setPending(true);
    setError("");
    try {
      onChange(await api.authenticate(mode, email, password));
      setPassword("");
      dialog.current.close();
    } catch (failure) {
      setError(failure.status === 409 ? "This email is already registered." :
        failure.status === 401 ? "Email or password is incorrect." :
        failure.status === 429 ? "Too many attempts. Please try again later." : "Could not sign in. Please try again.");
    } finally {
      setPending(false);
    }
  }

  async function signOut() {
    setPending(true);
    try {
      await api.logout();
      onChange(null);
    } catch {
      setError("Could not sign out. Please try again.");
    } finally {
      setPending(false);
    }
  }

  return <>
    {account ? <div className="account-signed-in">
      <button className="account-open" disabled={pending} onClick={signOut}>Sign out</button>
      <span className="account-email">{account.email}</span>
      {error && <span role="alert">{error}</span>}
    </div> : <button className="account-open" onClick={() => {
      setError("");
      dialog.current.showModal();
    }}>Sign in</button>}
    <dialog ref={dialog} className="home-dialog account-dialog" aria-labelledby="account-title"
      onCancel={(event) => { if (pending) event.preventDefault(); }}>
      <h2 id="account-title">{mode === "login" ? "Sign in" : "Create account"}</h2>
      {mode === "register" && <p className="account-explanation">Create an account to find and manage your events from any device.</p>}
      <form onSubmit={submit}>
        <label htmlFor="account-email">Email</label>
        <input id="account-email" type="email" autoComplete="email" maxLength={254}
          value={email} onChange={(event) => setEmail(event.target.value)} required disabled={pending} />
        <label htmlFor="account-password">Password</label>
        <input id="account-password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"}
          minLength={10} maxLength={128} value={password}
          onChange={(event) => setPassword(event.target.value)} required disabled={pending} />
        {mode === "register" && <small>Use at least 10 characters.</small>}
        {error && <p role="alert">{error}</p>}
        <div className="dialog-actions">
          <button type="button" disabled={pending} onClick={() => dialog.current.close()}>Cancel</button>
          <button className="home-primary" disabled={pending}>{mode === "login" ? "Sign in" : "Create account"}</button>
        </div>
      </form>
      <button className="account-switch" disabled={pending} onClick={() => {
        setMode(mode === "login" ? "register" : "login");
        setError("");
      }}>{mode === "login" ? "Create an account" : "Already have an account? Sign in"}</button>
    </dialog>
  </>;
}
