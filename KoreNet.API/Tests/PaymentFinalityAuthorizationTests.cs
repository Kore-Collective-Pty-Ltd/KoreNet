using System.Linq;
using System.Reflection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using PaymentFinality.Module.Controllers;
using Xunit;

namespace KoreNet.API.Tests
{
    /// <summary>
    /// Every action that advances, terminates or records payment-finality state must
    /// require the transition policy; only initiation is left to the host defaults.
    /// </summary>
    public class PaymentFinalityAuthorizationTests
    {
        [Fact]
        public void EveryStateChangingAction_RequiresTransitionPolicy()
        {
            var unguarded = typeof(PaymentFinalityController)
                .GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly)
                .Where(m => m.GetCustomAttributes<HttpPostAttribute>().Any(a => a.Template != "initiate"))
                .Where(m => !m.GetCustomAttributes<AuthorizeAttribute>()
                    .Any(a => a.Policy == PaymentFinalityController.TransitionPolicy))
                .Select(m => m.Name)
                .ToList();

            Assert.Empty(unguarded);
        }

        [Fact]
        public void Initiate_IsNotBehindTransitionPolicy()
        {
            var initiate = typeof(PaymentFinalityController).GetMethods()
                .Single(m => m.GetCustomAttributes<HttpPostAttribute>().Any(a => a.Template == "initiate"));

            Assert.DoesNotContain(initiate.GetCustomAttributes<AuthorizeAttribute>(),
                a => a.Policy == PaymentFinalityController.TransitionPolicy);
        }
    }
}
