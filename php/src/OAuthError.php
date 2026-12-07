<?php

declare(strict_types=1);

namespace Nexid\Examples;

/** An OAuth error response (RFC 6749 §5.2): `error` is the code, for example invalid_grant or authorization_pending. */
final class OAuthError extends \RuntimeException
{
    public function __construct(public readonly string $error, public readonly ?string $description = null)
    {
        parent::__construct($description ? "{$error}: {$description}" : $error);
    }
}
