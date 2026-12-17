using MediaBrowser.Common.Configuration;
using MediaBrowser.Common.Plugins;
using MediaBrowser.Controller;
using MediaBrowser.Controller.Plugins;
using MediaBrowser.Model.Plugins;
using MediaBrowser.Model.Serialization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ApplicationModels;
using Microsoft.Extensions.DependencyInjection;

namespace Jellyfin.Plugin.FastPeople;

public sealed class Plugin(IApplicationPaths paths, IXmlSerializer serializer)
    : BasePlugin<BasePluginConfiguration>(paths, serializer)
{
    public override Guid Id => new("5cd8eaed-fb0b-45ba-afb9-daf6fbb431c1");
    public override string Name => "Fast People";
    public override string Description => "Показывает локальные карточки персон и обновляет недостающие данные в фоне.";
}

public sealed class ServiceRegistrator : IPluginServiceRegistrator
{
    public void RegisterServices(IServiceCollection services, IServerApplicationHost applicationHost)
    {
        services.AddSingleton<RefreshPolicy>();
        services.Configure<MvcOptions>(options => options.Conventions.Add(new PersonConvention()));
    }

    private sealed class PersonConvention : IApplicationModelConvention
    {
        public void Apply(ApplicationModel application)
        {
            foreach (var controller in application.Controllers)
            {
                if (controller.ControllerType.FullName != "Jellyfin.Api.Controllers.UserLibraryController")
                {
                    continue;
                }

                foreach (var action in controller.Actions)
                {
                    if (action.ActionMethod.Name is "GetItem" or "GetItemLegacy")
                    {
                        action.Filters.Add(new TypeFilterAttribute(typeof(PersonFilter)));
                    }
                }
            }
        }
    }
}
