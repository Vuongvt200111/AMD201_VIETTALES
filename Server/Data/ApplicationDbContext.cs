using Microsoft.EntityFrameworkCore;
using Server.Models;

namespace Server.Data;

public class ApplicationDbContext : DbContext
{
    public ApplicationDbContext(DbContextOptions<ApplicationDbContext> options) : base(options) { }

    public DbSet<ApplicationUser> ApplicationUsers => Set<ApplicationUser>();
    public DbSet<RunHistory> RunHistories => Set<RunHistory>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        // Unique constraint for (UserId, ClientRunId) to prevent duplicates
        modelBuilder.Entity<RunHistory>()
            .HasIndex(r => new { r.UserId, r.ClientRunId })
            .IsUnique();

        // Index for leaderboard queries
        modelBuilder.Entity<RunHistory>()
            .HasIndex(r => new { r.FinalScore, r.Result });
    }
}
