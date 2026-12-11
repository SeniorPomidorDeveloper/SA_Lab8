INSERT INTO public.users (username, password, serverkey, salt, iterationcount)
VALUES (%(username)s, %(stored_key)s, %(server_key)s, %(salt)s, %(iterations)s)
ON CONFLICT (username) DO NOTHING;
