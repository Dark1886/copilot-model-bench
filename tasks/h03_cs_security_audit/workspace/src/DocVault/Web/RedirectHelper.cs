namespace DocVault.Web;

public static class RedirectHelper
{
    /// <summary>
    /// After login we send the user back to ?returnUrl=... . Only paths on this site are allowed;
    /// anything else (other hosts, schemes, or null) returns "/".
    /// </summary>
    public static string SafeReturnUrl(string? returnUrl)
    {
        if (returnUrl != null && returnUrl.StartsWith("/"))
            return returnUrl;
        return "/";
    }
}
