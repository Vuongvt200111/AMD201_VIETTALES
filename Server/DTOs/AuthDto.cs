namespace Server.DTOs;

public class RegisterRequest
{
    public string PlayerName { get; set; } = string.Empty;
    public string? DeviceId { get; set; }
}

public class RegisterResponse
{
    public string Token { get; set; } = string.Empty;
    public int UserId { get; set; }
}

public class LoginRequest
{
    public string UserName { get; set; } = string.Empty;
    public string Password { get; set; } = string.Empty;
}

public class LoginResponse
{
    public string Token { get; set; } = string.Empty;
}
