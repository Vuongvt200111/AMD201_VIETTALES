using Server.Data;
using Server.DTOs;
using Server.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.IdentityModel.Tokens;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;

namespace Server.Services;

public interface IAuthService
{
    Task<RegisterResponse> RegisterAsync(RegisterRequest request);
    Task<LoginResponse> LoginAsync(LoginRequest request);
    Task<ApplicationUser?> GetUserFromTokenAsync(string token);
}

public class AuthService : IAuthService
{
    private readonly ApplicationDbContext _db;
    private readonly string _jwtKey;
    private readonly string _jwtIssuer;
    private readonly string _jwtAudience;
    private readonly int _jwtExpiryMinutes;

    public AuthService(
        ApplicationDbContext db,
        IConfiguration config)
    {
        _db = db;
        _jwtKey = config["Jwt:Key"]!;
        _jwtIssuer = config["Jwt:Issuer"]!;
        _jwtAudience = config["Jwt:Audience"]!;
        _jwtExpiryMinutes = int.Parse(config["Jwt:ExpiryMinutes"] ?? "1440");
    }

    public async Task<RegisterResponse> RegisterAsync(RegisterRequest request)
    {
        // Independent device identifier (device_id) to prevent account collisions across devices sharing the default "Thanh Giong" name
        string? normalizedDevice = null;
        if (!string.IsNullOrWhiteSpace(request.DeviceId))
        {
            var cleaned = new string(request.DeviceId.Where(c => char.IsLetterOrDigit(c) || c == '-' || c == '_').ToArray());
            if (!string.IsNullOrEmpty(cleaned))
            {
                normalizedDevice = cleaned.Length > 64 ? cleaned[..64] : cleaned;
            }
        }

        ApplicationUser? existing;
        string targetUserName;

        if (!string.IsNullOrEmpty(normalizedDevice))
        {
            targetUserName = $"dev_{normalizedDevice}";
            existing = await _db.ApplicationUsers
                .FirstOrDefaultAsync(u => u.UserName == targetUserName);
        }
        else
        {
            var rawUserName = $"player_{request.PlayerName}_{Guid.NewGuid():N}";
            targetUserName = rawUserName.Length > 80 ? rawUserName[..80] : rawUserName;
            existing = await _db.ApplicationUsers
                .FirstOrDefaultAsync(u => u.PlayerName == request.PlayerName);
        }

        if (existing != null)
        {
            if (!string.IsNullOrWhiteSpace(request.PlayerName) && existing.PlayerName != request.PlayerName)
            {
                existing.PlayerName = request.PlayerName;
                existing.UpdatedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();
            }
            var token = GenerateJwtToken(existing);
            return new RegisterResponse
            {
                Token = token,
                UserId = existing.Id
            };
        }

        var passwordHash = BCrypt.Net.BCrypt.HashPassword(Guid.NewGuid().ToString("N"));

        var user = new ApplicationUser
        {
            UserName = targetUserName,
            PlayerName = request.PlayerName,
            PasswordHash = passwordHash,
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };

        _db.ApplicationUsers.Add(user);
        await _db.SaveChangesAsync();

        var newToken = GenerateJwtToken(user);
        return new RegisterResponse
        {
            Token = newToken,
            UserId = user.Id
        };
    }

    public async Task<LoginResponse> LoginAsync(LoginRequest request)
    {
        var user = await _db.ApplicationUsers
            .FirstOrDefaultAsync(u => u.UserName == request.UserName);

        if (user == null || !BCrypt.Net.BCrypt.Verify(request.Password, user.PasswordHash))
        {
            throw new UnauthorizedAccessException("Invalid credentials");
        }

        var token = GenerateJwtToken(user);
        return new LoginResponse { Token = token };
    }

    public async Task<ApplicationUser?> GetUserFromTokenAsync(string token)
    {
        try
        {
            var handler = new JwtSecurityTokenHandler();
            var jwtToken = handler.ReadJwtToken(token);
            var userIdClaim = jwtToken.Claims.FirstOrDefault(c => c.Type == ClaimTypes.NameIdentifier);

            if (userIdClaim == null) return null;

            return await _db.ApplicationUsers
                .FirstOrDefaultAsync(u => u.Id.ToString() == userIdClaim.Value);
        }
        catch
        {
            return null;
        }
    }

    private string GenerateJwtToken(ApplicationUser user)
    {
        var key = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(_jwtKey));
        var credentials = new SigningCredentials(key, SecurityAlgorithms.HmacSha256);

        var claims = new[]
        {
            new Claim(ClaimTypes.NameIdentifier, user.Id.ToString()),
            new Claim(ClaimTypes.Name, user.UserName),
            new Claim("PlayerName", user.PlayerName)
        };

        var token = new JwtSecurityToken(
            issuer: _jwtIssuer,
            audience: _jwtAudience,
            claims: claims,
            expires: DateTime.UtcNow.AddMinutes(_jwtExpiryMinutes),
            signingCredentials: credentials
        );

        return new JwtSecurityTokenHandler().WriteToken(token);
    }
}
