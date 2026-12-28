const pause = (ms: number) => new Promise<void>((done) => setTimeout(done, ms));

// A browser may keep a "not found" answer it met during a release. Ask past the
// cache for every code file this page has asked for that is not usable.
async function repairFiles(error: unknown) {
  const named = String((error as Error | undefined)?.message ?? '').match(/(?:https?:\/)?\/\S+\.(?:js|css)/)?.[0];
  const urls = new Set([...document.querySelectorAll<HTMLLinkElement>('link[rel="modulepreload"], link[rel="stylesheet"]')].map((el) => el.href));
  if (named) urls.add(new URL(named, location.href).href);
  await Promise.all([...urls].filter((url) => new URL(url).origin === location.origin).map(async (url) => {
    try {
      if (!(await fetch(url)).ok) await fetch(url, { cache: 'reload' });
    } catch { /* The next attempt reports a lasting failure. */ }
  }));
}

/** Load a later part of the app. Try again before giving up on a missing file. */
export async function loadAgain<T>(load: () => Promise<T>, waits = [600, 1500, 3000, 6000]): Promise<T> {
  for (const wait of waits) {
    try {
      return await load();
    } catch (error) {
      if (location.protocol === 'file:') throw error;
      await pause(wait);
      await repairFiles(error);
    }
  }
  return load();
}
